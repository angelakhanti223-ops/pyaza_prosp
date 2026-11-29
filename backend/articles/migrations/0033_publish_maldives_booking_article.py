"""Publish the approved Maldives guide and install its bundled photographs."""

import hashlib
import json
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import migrations
from django.utils import timezone


BUNDLE = Path(__file__).resolve().parent.parent / 'editorial' / 'maldives_20261129'


def existing_or_create(model, database, name, slug):
    """Both name and slug are unique; preserve existing editorial references."""
    objects = model.objects.using(database)
    existing = objects.filter(name=name).first() or objects.filter(slug=slug).first()
    if existing is not None:
        return existing
    return objects.get_or_create(name=name, defaults={'slug': slug})[0]


def publish_article(apps, schema_editor):
    database = schema_editor.connection.alias
    Article = apps.get_model('articles', 'Article')
    Category = apps.get_model('articles', 'Category')
    Tag = apps.get_model('articles', 'Tag')
    manifest = json.loads((BUNDLE / 'manifest.json').read_text(encoding='utf-8'))

    # Do not replace a draft, publication or editor's changes at the same URL.
    if Article.objects.using(database).filter(slug=manifest['slug']).exists():
        return

    # Validate every source before writing media or publishing the database row.
    photos = {}
    for filename, metadata in manifest['assets'].items():
        data = (BUNDLE / filename).read_bytes()
        if hashlib.sha256(data).hexdigest() != metadata['sha256']:
            raise ValueError(f'Maldives article photograph checksum mismatch: {filename}')
        photos[filename] = data
    content = (BUNDLE / 'content.html').read_text(encoding='utf-8')
    storage_names = {}
    for filename, data in photos.items():
        name = f'articles/editorial/maldives/{filename}'
        if not default_storage.exists(name):
            name = default_storage.save(name, ContentFile(data))
        storage_names[filename] = name
        url = default_storage.url(name)
        if not url.startswith(('/', 'https://', 'http://')):
            url = '/' + url
        content = content.replace(f'__MALDIVES_MEDIA__/{filename}', url)
    if '__MALDIVES_MEDIA__' in content:
        raise ValueError('Maldives article contains an unresolved photograph URL')

    category = existing_or_create(Category, database, 'Советы туристам', 'sovety-turistam')
    article = Article.objects.using(database).create(
        slug=manifest['slug'], title=manifest['title'],
        excerpt=manifest['excerpt'], content=content,
        seo_title=manifest['seo_title'], seo_description=manifest['seo_description'],
        featured_image=storage_names[manifest['featured_image']],
        og_image=storage_names[manifest['featured_image']],
        category=category, status='published', published_at=timezone.now(),
    )
    for name, slug in [
        ('Мальдивы', 'maldivy'), ('Раннее бронирование', 'rannee-bronirovanie'),
        ('Горящие туры', 'goryashchie-tury'), ('Отели Мальдив', 'oteli-maldiv'),
        ('Noku Maldives', 'noku-maldives'), ('Sun Siyam Iru Veli', 'sun-siyam-iru-veli'),
        ('Cinnamon Velifushi', 'cinnamon-velifushi'),
    ]:
        tag = existing_or_create(Tag, database, name, slug)
        article.tags.add(tag)


class Migration(migrations.Migration):
    dependencies = [('articles', '0032_page_read_sessions')]
    # Reversing a code release must not delete a published article or shared media.
    operations = [migrations.RunPython(publish_article, migrations.RunPython.noop)]
