"""Carry November targets into December, without facts or completed activities."""
from django.db import migrations

TARGETS = {
    'turnover_target': '5000000.00',
    'commission_receipts_target': '220000.00',
    'leads_target': 150,
    'conversion_target': '30.00',
    'commission_rate_target': '9.00',
    'russian_express_target': '1000000.00',
    'resort_space_target': '500000.00',
    'resort_target': '500000.00',
    'space_target': '500000.00',
    'articles_target': 5,
}

def seed(apps, schema_editor):
    Goals = apps.get_model('leads', 'OfficeGoals')
    objects = Goals.objects.using(schema_editor.connection.alias)
    if objects.filter(year=2026, month=12).exists():
        return
    november = objects.filter(year=2026, month=11).first()
    targets = {field: getattr(november, field) if november else value for field, value in TARGETS.items()}
    # Editorial goals repeat monthly; November-specific preparation tasks do not.
    activities = [
        {'id': f'article-{i}', 'title': f'Статья {i} из {targets["articles_target"]}',
         'target': 'Опубликовать в декабре', 'note': 'Отметить после публикации на сайте.',
         'category': 'product', 'completed': False}
        for i in range(1, (targets['articles_target'] or 0) + 1)
    ]
    objects.get_or_create(year=2026, month=12, defaults={
        **targets, 'commission_basis': 'cash_receipts',
        'commission_receipts_actual': None, 'activities': activities,
    })

class Migration(migrations.Migration):
    dependencies = [('leads', '0030_seed_december_2026_work_schedule')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
