from unittest.mock import patch
from django.test import TestCase, override_settings
from django.core.management.base import CommandError
from django.core.exceptions import ValidationError

from leads.models import Lead, TourOperator, UonSupplier
from .adapters import build_request_payload
from .management.commands.uon_reconcile import catalog, pages
from .reconcile import reconcile


class ReconcileTests(TestCase):
    def setUp(self):
        self.op = TourOperator.objects.create(brand_name='Test', inn='001')
        self.partner = UonSupplier.objects.create(uon_id='7', name='Test', kind='Туроператор',
                                                  inn='001', operator=self.op, verified=True)
        self.lead = Lead.objects.create(name='Test', phone='123', uon_request_id='45', paid_amount=100)
        self.data = dict(id=45, supplier_id=7, supplier_inn='001', reservation_number='0005',
                         date_begin='2027-01-05', date_end='2027-01-10')

    def test_preview_repeat_and_outbound(self):
        self.assertEqual(reconcile(self.data), 'would_fill')
        self.lead.refresh_from_db()
        self.assertFalse(self.lead.booking_number)
        self.assertEqual(reconcile(self.data, apply=True), 'filled')
        self.assertEqual(reconcile(self.data, apply=True), 'matched')
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.paid_amount, 100)
        self.assertEqual(str(self.lead.return_date), '2027-01-10')
        payload = build_request_payload(self.lead)
        self.assertEqual(payload['r_tour_operator_id'], '7')
        self.assertEqual(payload['r_reservation_number'], '0005')

    def test_no_guess_by_booking_or_ticket(self):
        Lead.objects.filter(pk=self.lead.pk).update(uon_request_id='', uon_ticket_id='45',
                                                    booking_number='0005', tour_operator_ref=self.op)
        self.assertEqual(reconcile(self.data, apply=True), 'unlinked')

    def test_duplicates(self):
        Lead.objects.create(name='B', phone='456', uon_request_id='45')
        self.assertEqual(reconcile(self.data, apply=True), 'duplicate')

    def test_no_overwrites(self):
        for key, val, expected in [('supplier_inn','002','inn_conflict'),
                                   ('date_end','2026-01-01','date_conflict')]:
            self.assertEqual(reconcile({**self.data, key:val}, apply=True), expected)
        Lead.objects.filter(pk=self.lead.pk).update(booking_number='other')
        self.assertEqual(reconcile(self.data, apply=True), 'booking_conflict')
        self.lead.refresh_from_db()
        self.assertIsNone(self.lead.tour_operator_ref_id)

    def test_change_needs_review(self):
        items = [dict(id=7, name='Test', type='Туроператор', inn='002')]
        catalog(items, False)
        self.assertTrue(UonSupplier.objects.get().verified)
        catalog(items, True)
        self.assertFalse(UonSupplier.objects.get().verified)
        self.assertEqual(reconcile(self.data, apply=True), 'supplier_review')
        self.lead.tour_operator_ref = self.op
        self.assertNotIn('r_tour_operator_id', build_request_payload(self.lead))

    def test_non_operator(self):
        self.partner.kind = 'Страхование'
        with self.assertRaises(ValidationError):
            self.partner.full_clean()

    @override_settings(UON_API_BASE_URL='https://api.u-on.ru', UON_API_KEY='test', UON_MOCK_MODE=False)
    @patch('integrations.management.commands.uon_reconcile.time.sleep')
    @patch('integrations.management.commands.uon_reconcile.requests.get')
    def test_pagination(self, get, sleep):
        get.return_value.status_code = 200
        item = {'supplier':[{'id':7}]}
        get.return_value.json.side_effect = [item, {'supplier':[]}, item, item]
        self.assertEqual(list(pages('suppliers','supplier')), [{'id':7}])
        with self.assertRaises(CommandError):
            list(pages('suppliers','supplier'))

    @override_settings(UON_MOCK_MODE=False)
    @patch('integrations.tasks._sync_tasks_from_reminders')
    @patch('integrations.tasks.get_uon_adapter')
    def test_request_mirror(self, adapter, reminders):
        from .models import UonRequestRecord
        from .serializers import UonRequestRecordSerializer
        from .tasks import sync_uon_request
        adapter.return_value.get_request.return_value = self.data
        for _ in range(2):
            self.assertTrue(sync_uon_request('45'))
        record = UonRequestRecord.objects.get()
        self.assertEqual(str(record.date_begin), "2027-01-05")
        self.assertEqual(UonRequestRecordSerializer(record).data['supplier_id'], '7')
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.booking_number, '0005')

    def test_sentinel_is_not_a_trip_date(self):
        self.assertEqual(reconcile(dict(self.data, date_begin='0001-01-01 00:00'), apply=True), 'filled')
        self.lead.refresh_from_db()
        self.assertIsNone(self.lead.departure_date)

    def test_plural_and_other_categories(self):
        self.partner.kind = 'Туроператоры'
        self.assertTrue(self.partner.compatible())
        self.partner.kind = 'Авиакомпании'
        self.assertFalse(self.partner.compatible())

    @override_settings(UON_CABINET_URL='https://example.test/')
    def test_link_only_with_system_id(self):
        from .models import UonRequestRecord
        from .reconcile import request_url
        row = UonRequestRecord(uon_id='41', raw_data={'id': 41})
        self.assertIsNone(request_url(row))
        row.raw_data.update(id_system=57)
        self.assertEqual(request_url(row), 'https://example.test/request_edit.php?r_id=57')
        row.raw_data.update(id=42)
        self.assertIsNone(request_url(row))

    def test_two_requests_one_booking(self):
        from .models import UonRequestRecord
        UonRequestRecord.objects.create(uon_id='50', reservation_number='0005',
                                        raw_data={'id':50, 'supplier_id':'7'})
        self.assertEqual(reconcile(self.data, apply=True), 'possible_duplicate')
        self.lead.refresh_from_db()
        self.assertFalse(self.lead.booking_number)

    def test_multiple_booking_numbers(self):
        self.assertEqual(reconcile(dict(self.data, reservation_number='123,456'), apply=True),
                         'multiple_bookings')
