"""Continue existing staff payroll settings in December; preserve manual plans."""
from django.db import migrations

def seed(apps, schema_editor):
    alias = schema_editor.connection.alias
    Plan = apps.get_model('leads', 'MonthlyPlan')
    Shift = apps.get_model('leads', 'WorkShift')
    User = apps.get_model('accounts', 'User')
    plans = Plan.objects.using(alias)
    manager_ids = set(plans.filter(year=2026, month=11).values_list('manager_id', flat=True))
    manager_ids.update(Shift.objects.using(alias).filter(date__year=2026,date__month=12).values_list('manager_id',flat=True))
    for manager in User.objects.using(alias).filter(pk__in=manager_ids, is_active=True):
        previous = plans.filter(manager_id=manager.pk, year=2026, month__lte=11).order_by('-month').first()
        defaults = {'base_salary': previous.base_salary, 'bonus_percent': previous.bonus_percent} if previous else {}
        plans.get_or_create(manager_id=manager.pk,year=2026,month=12,defaults=defaults)

class Migration(migrations.Migration):
    dependencies = [('leads', '0031_seed_december_2026_office_goals')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
