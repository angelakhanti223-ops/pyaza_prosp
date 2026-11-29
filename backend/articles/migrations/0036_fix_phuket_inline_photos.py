"""Restore inline photographs without replacing the article's editorial text."""
import html
import json
import re
from pathlib import Path
from django.db import migrations

BUNDLE = Path(__file__).resolve().parent.parent / 'editorial' / 'phuket_20261129'

def repair_content(content):
    manifest = json.loads((BUNDLE / 'manifest.json').read_text(encoding='utf-8'))
    def image(match):
        url = html.unescape(match.group('url'))
        filename = url.rsplit('/', 1)[-1]
        if filename not in manifest['assets']:
            return match.group(0)
        alt = manifest['assets'][filename]['alt'] or 'Иллюстрация экскурсии на Пхукете'
        return ('<img class="phuket-inline-photo" src="' + html.escape(url, quote=True)
                + '" alt="' + html.escape(alt, quote=True)
                + '" loading="lazy" decoding="async" width="1536" height="1024"'
                + ' style="display:block;width:100%;height:auto;object-fit:cover;margin:0">')
    content = re.sub(r'<a\b[^>]*class="photo-open"[^>]*href="(?P<url>[^"]+)"[^>]*>Открыть фото</a>', image, content)
    content = content.replace('<div class="photo-actions"><span>Нажмите на изображение, чтобы увеличить</span></div>', '')
    return content

def fix_photos(apps, schema_editor):
    Article = apps.get_model('articles', 'Article')
    objects = Article.objects.using(schema_editor.connection.alias)
    article = objects.filter(slug='ekskursii-na-phukete-chto-posmotret').first()
    if article is None or 'phuket-guide' not in article.content:
        return
    repaired = repair_content(article.content)
    if repaired != article.content:
        objects.filter(pk=article.pk, content=article.content).update(content=repaired)

class Migration(migrations.Migration):
    dependencies = [('articles', '0035_publish_phuket_excursions_article')]
    operations = [migrations.RunPython(fix_photos, migrations.RunPython.noop)]
