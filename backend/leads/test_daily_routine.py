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
