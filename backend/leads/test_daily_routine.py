from datetime import date
from importlib import import_module
from django.apps import apps
from django.contrib.auth import get_user_model
from types import SimpleNamespace
from django.test import TestCase
from rest_framework.test import APIClient
from .models import DailyOfficeProgress, WorkShift

class DailyRoutineTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='routine-manager', role='manager')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_requires_authentication(self):
        self.assertIn(APIClient().get('/api/crm/daily-routine/').status_code, [401, 403])

    def test_day_is_independent_and_get_does_not_create_records(self):
        result = self.client.get('/api/crm/daily-routine/', {'date':'2026-12-03'})
        self.assertEqual(len(result.data['tasks']), 4)
        self.assertFalse(DailyOfficeProgress.objects.exists())
        self.client.patch('/api/crm/daily-routine/', {'date':'2026-12-03', 'code':'old_clients', 'progress':2}, format='json')
        result = self.client.get('/api/crm/daily-routine/', {'date':'2026-12-04'})
        self.assertTrue(all(t['progress']==0 for t in result.data['tasks']))
        other = get_user_model().objects.create_user(username='routine-other', role='manager')
        self.client.force_authenticate(other)
        result = self.client.get('/api/crm/daily-routine/', {'date':'2026-12-03'})
        self.assertEqual(result.data['tasks'][3]['progress'],2)

    def test_repeated_save_reset_and_validation(self):
        url='/api/crm/daily-routine/'
        for progress in (1,1,0):
            self.assertEqual(self.client.patch(url, {'date':'2026-12-03','code':'hot_tours','progress':progress}, format='json').status_code,200)
        self.assertEqual(DailyOfficeProgress.objects.count(),1)
        self.assertEqual(DailyOfficeProgress.objects.get().progress,0)
        for payload in [dict(code='unknown',progress=0),dict(code='hot_tours',progress=2),dict(code='old_clients',progress=4),dict(code='old_clients',progress=-1)]:
            self.assertEqual(self.client.patch(url,{'date':'2026-12-03',**payload},format='json').status_code,400)
        self.assertEqual(self.client.get(url,{'date':'nonsense'}).status_code,400)

class DecemberRosterTests(TestCase):
    def test_roster_exceptions_and_other_months_preserved(self):
        User=get_user_model()
        elena=User.objects.create_user(username='elena',first_name='Елена')
        kat=User.objects.create_user(username='ekaterina',first_name='Екатерина')
        WorkShift.objects.create(date=date(2026,11,30),manager=elena)
        migration=import_module('leads.migrations.0030_seed_december_2026_work_schedule')
        editor=SimpleNamespace(connection=SimpleNamespace(alias="default"))
        migration.seed(apps,editor)
        migration.seed(apps,editor)
        self.assertEqual(WorkShift.objects.filter(date__year=2026,date__month=12).count(),31)
        for day in range(1,32):
            expected=kat if ((day-1)//3)%2==0 else elena
            if day==12:expected=kat
            if day==20:expected=elena
            self.assertEqual(WorkShift.objects.get(date=date(2026,12,day)).manager_id,expected.pk)
        self.assertEqual(WorkShift.objects.get(date=date(2026,11,30)).manager_id,elena.pk)

class DecemberGoalsTests(TestCase):
    def test_targets_copied_but_facts_and_checks_are_not(self):
        from .models import OfficeGoals
        Goals=OfficeGoals
        Goals.objects.filter(year=2026,month=12).delete()
        november=Goals.objects.get(year=2026,month=11)
        november.commission_receipts_actual=12345
        november.save()
        migration=import_module('leads.migrations.0031_seed_december_2026_office_goals')
        editor=SimpleNamespace(connection=SimpleNamespace(alias='default'))
        migration.seed(apps,editor)
        december=Goals.objects.get(year=2026,month=12)
        for field in migration.TARGETS:
            self.assertEqual(getattr(december,field),getattr(november,field))
        self.assertIsNone(december.commission_receipts_actual)
        self.assertTrue(all(not a['completed'] for a in december.activities))
        self.assertTrue(all('декабре' in a['target'] for a in december.activities))
        december.commission_receipts_target=333333
        december.activities[0]['completed']=True
        december.save()
        migration.seed(apps,editor)
        december.refresh_from_db()
        self.assertEqual(december.commission_receipts_target,333333)
        self.assertTrue(december.activities[0]['completed'])
        november.refresh_from_db()
        self.assertEqual(november.commission_receipts_actual,12345)

class DecemberPersonalPlansTests(TestCase):
    def test_existing_settings_continue_without_overwriting_manual_december(self):
        from decimal import Decimal
        from .models import MonthlyPlan
        User=get_user_model()
        manager=User.objects.create_user(username='personal-plan',role='manager')
        MonthlyPlan.objects.create(manager=manager,year=2026,month=11,base_salary=30000,bonus_percent=0)
        migration=import_module('leads.migrations.0032_restore_december_personal_plans')
        editor=SimpleNamespace(connection=SimpleNamespace(alias='default'))
        migration.seed(apps,editor)
        december=MonthlyPlan.objects.get(manager=manager,year=2026,month=12)
        self.assertEqual(december.base_salary,Decimal('30000'))
        self.assertEqual(december.bonus_percent,0)
        december.base_salary=31000
        december.save()
        migration.seed(apps,editor)
        december.refresh_from_db()
        self.assertEqual(december.base_salary,31000)
        self.client.force_login(manager)
        response=self.client.get('/api/crm/plan/',{'year':2026,'month':12})
        self.assertEqual(response.status_code,200)
        self.assertEqual(len(response.json()['rows']),1)
        self.assertEqual(response.json()['rows'][0]['actual'],0)
        self.assertEqual(response.json()['rows'][0]['salary'],31000)
