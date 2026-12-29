"""Reconcile only links established by request ID, never by client or reservation."""
from datetime import date

from django.db import transaction
from django.utils.timezone import now
from leads.models import Lead, UonSupplier


def clean(value):
    return str(value or '').strip()


@transaction.atomic
def reconcile(data, *, apply=False):
    rid = clean(data.get('id'))
    if len(rid) > 64 or not rid.isdecimal() or not int(rid):
        return 'invalid_id'
    rows = list(Lead.objects.select_for_update().filter(uon_request_id=rid).order_by('pk')[:2])
    if not rows:
        return 'unlinked'
    if len(rows) != 1:
        return 'duplicate'
    lead = rows[0]
    sid = clean(data.get('supplier_id'))
    booking = clean(data.get('reservation_number'))
    if ',' in booking:
        return 'multiple_bookings'
    if sid and booking:
        from .models import UonRequestRecord
        others = UonRequestRecord.objects.filter(reservation_number=booking).exclude(uon_id=rid)
        if any(clean((raw or {}).get('supplier_id')) == sid
               for raw in others.values_list('raw_data', flat=True) if isinstance(raw, dict)):
            return 'possible_duplicate'
    if len(booking) > 100 or (booking and lead.booking_number and lead.booking_number != booking):
        return 'booking_conflict'
    supplier = UonSupplier.objects.select_for_update().filter(uon_id=sid, verified=True).first()
    if not sid.isdecimal() or not supplier or not supplier.compatible():
        return 'supplier_review'
    inn = clean(data.get('supplier_inn'))
    if inn and inn not in (supplier.inn, supplier.operator.inn):
        return 'inn_conflict'
    if lead.tour_operator_ref_id and lead.tour_operator_ref_id != supplier.operator_id:
        return 'operator_conflict'
    if not lead.tour_operator_ref_id and lead.tour_operator and (
            lead.tour_operator.strip().casefold() != supplier.operator.brand_name.strip().casefold()):
        return 'legacy_conflict'
    changes = {}
    if not lead.tour_operator_ref_id:
        changes['tour_operator_ref_id'] = supplier.operator_id
    if booking and not lead.booking_number:
        changes['booking_number'] = booking
    for local, remote in [('departure_date', 'date_begin'), ('return_date', 'date_end')]:
        value = clean(data.get(remote))[:10]
        if not value or value in ('0000-00-00', '0001-01-01'):
            continue
        try:
            day = date.fromisoformat(value)
        except ValueError:
            return 'invalid_date'
        if getattr(lead, local) and getattr(lead, local) != day:
            return 'date_conflict'
        if not getattr(lead, local):
            changes[local] = day
    start = changes.get('departure_date', lead.departure_date)
    end = changes.get('return_date', lead.return_date)
    if start and end and end < start:
        return 'date_conflict'
    if not changes:
        return 'matched'
    if not apply:
        return 'would_fill'
    # Never trigger outbound integration or create follow-up tasks for a backfill.
    Lead.objects.filter(pk=lead.pk).update(updated_at=now(), **changes)
    return 'filled'


def request_url(record):
    from django.conf import settings
    raw = record.raw_data
    if not isinstance(raw, dict) or clean(raw.get('id')) != record.uon_id:
        return None
    system_id = clean(raw.get('id_system'))
    if not system_id.isascii() or not system_id.isdecimal() or not system_id.strip('0'):
        return None
    return f"{settings.UON_CABINET_URL.rstrip('/')}/request_edit.php?r_id={system_id}"
