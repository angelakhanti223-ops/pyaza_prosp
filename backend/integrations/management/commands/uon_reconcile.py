"""Read-only towards U-ON. No writes locally without --apply."""
import re
import time
from collections import Counter
from datetime import date

import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from integrations.models import UonRequestRecord
from integrations.reconcile import clean, reconcile
from leads.models import TourOperator, UonSupplier


def pages(prefix, resource):
    if (settings.UON_MOCK_MODE or not re.fullmatch('[a-zA-Z0-9]+', settings.UON_API_KEY or '')
            or settings.UON_API_BASE_URL.rstrip('/') != 'https://api.u-on.ru'):
        raise CommandError('Проверьте реальный режим U-ON, ключ и адрес API.')
    seen = set()
    for page in range(1, 1001):
        try:
            response = requests.get(
                f'https://api.u-on.ru/{settings.UON_API_KEY}/{prefix}/{page}.json',
                timeout=20, allow_redirects=False)
            if response.status_code != 200:
                raise CommandError(f'U-ON HTTP {response.status_code}, страница {page}')
            body = response.json()
        except (requests.RequestException, ValueError):
            raise CommandError(f'Ошибка получения страницы {page}') from None
        if isinstance(body, dict):
            if body.get('error') or str(body.get('result', 200)) != '200':
                raise CommandError('API отклонил запрос')
            body = body.get(resource, body.get(resource + 's'))
        if not isinstance(body, list):
            raise CommandError(f'Неизвестный ответ U-ON, страница {page}')
        if not body:
            return
        for item in body:
            uid = clean(item.get('id')) if isinstance(item, dict) else ''
            if not re.fullmatch('[1-9][0-9]{0,63}', uid) or uid in seen:
                raise CommandError(f'Пустой или повторный ID, страница {page}')
            seen.add(uid)
            yield item
        time.sleep(0.6)
    raise CommandError('Превышен лимит страниц')


@transaction.atomic
def catalog(items, apply):
    totals = Counter()
    for item in items:
        uid = clean(item['id'])
        fields = {k: clean(item.get(k)) for k in ('name', 'inn', 'ogrn', 'kpp', 'type_id')}
        fields.update(legal_name=clean(item.get('name_official')), kind=clean(item.get('type')))
        row = UonSupplier.objects.select_for_update().filter(uon_id=uid).first()
        if not row:
            totals['new'] += 1
            row = UonSupplier(uon_id=uid)
        elif any(getattr(row, k) != v for k, v in fields.items()):
            totals['changed'] += 1
            row.verified = False
        for key, value in fields.items():
            setattr(row, key, value)
        row.full_clean()
        if row.kind.casefold() == 'туроператор' and not row.verified:
            matches = TourOperator.objects.filter(inn=row.inn, is_active=True) if row.inn else None
            totals['unique_inn_candidate' if matches is not None and matches.count() == 1
                   else 'review'] += 1
        if apply:
            row.save()
    return totals


class Command(BaseCommand):
    help = 'Сверка партнеров или заявок U-ON. Без --apply только отчет.'

    def add_arguments(self, parser):
        parser.add_argument('mode', choices=['suppliers', 'mirror', 'updated'])
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--since', type=date.fromisoformat)
        parser.add_argument('--until', type=date.fromisoformat)

    def handle(self, mode, apply, since, until, **kwargs):
        self.stdout.write('Запись в CRM' if apply else 'Без записи')
        if mode == 'suppliers':
            items = list(pages('suppliers', 'supplier'))
            self.stdout.write(str(Counter(clean(x.get('type')) for x in items)))
            self.stdout.write(str(catalog(items, apply)))
            return
        if mode == 'updated':
            if not since or not until or not 0 <= (until - since).days <= 364:
                raise CommandError('Укажите --since и --until за период до 365 дней')
            ids = [str(x['id']) for x in pages(f'requests/updated/{since}/{until}', 'request')]
            self.stdout.write(f'Заявок за период: {len(ids)}')
            if apply:
                from integrations.tasks import sync_uon_request
                for uid in ids:
                    if not sync_uon_request(uid):
                        raise CommandError(f'Не загружена заявка {uid}')
                    time.sleep(0.6)
            return
        totals = Counter()
        for row in UonRequestRecord.objects.only('uon_id', 'raw_data').iterator():
            data = row.raw_data
            state = (reconcile(data, apply=apply) if isinstance(data, dict)
                     and clean(data.get('id')) == row.uon_id else 'invalid_id')
            totals[state] += 1
            if state != 'matched':
                self.stdout.write(f'{row.uon_id} {state}')
        self.stdout.write(str(totals))
