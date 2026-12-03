"""December 3/3 roster, with mutually covered shifts on December 12 and 20."""
from datetime import date
import importlib
import logging
from django.db import migrations

def seed(apps, schema_editor):
    finder = importlib.import_module('leads.migrations.0023_seed_november_2026_work_schedule')._find_user
    users = apps.get_model('accounts', 'User').objects.using(schema_editor.connection.alias)
    elena = finder(users, 'elena', 'Елена', fallback='admin')
    ekaterina = finder(users, 'ekaterina', 'Екатерина')
    if not elena or not ekaterina or elena.pk == ekaterina.pk:
        logging.getLogger(__name__).warning('Декабрьский график не заполнен: нужны разные учетные записи Елены и Екатерины.')
        return
    shifts = apps.get_model('leads', 'WorkShift').objects.using(schema_editor.connection.alias)
    for day in range(1, 32):
        worker = ekaterina if ((day - 1) // 3) % 2 == 0 else elena
        if day == 12:
            worker = ekaterina
        if day == 20:
            worker = elena
        shifts.update_or_create(date=date(2026, 12, day), defaults={'manager_id': worker.pk})

class Migration(migrations.Migration):
    dependencies = [('leads', '0029_daily_office_progress')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
