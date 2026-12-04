#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
COMPOSE_FILE="docker-compose.prod.yml"
docker compose -f "$COMPOSE_FILE" build backend frontend
BACKUP_DIR="${SLETAT_BACKUP_DIR:-/opt/sletat-backups}"
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
umask 077
BACKUP_FILE="$BACKUP_DIR/before-daily-routine-$(date -u +%Y%m%d-%H%M%S)-$$.sql.gz"
docker compose -f "$COMPOSE_FILE" exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$BACKUP_FILE"
gzip -t "$BACKUP_FILE"
echo "Резервная копия: $BACKUP_FILE"
docker compose -f "$COMPOSE_FILE" run --rm --no-deps backend python manage.py migrate leads --noinput
docker compose -f "$COMPOSE_FILE" up -d --no-deps backend frontend
docker compose -f "$COMPOSE_FILE" exec -T backend python manage.py shell <<'PY'
from datetime import date
from django.contrib.auth import get_user_model
from rest_framework.test import APIRequestFactory, force_authenticate
from leads.models import DailyOfficeProgress, WorkShift, OfficeGoals, MonthlyPlan
from leads.daily_routine import DailyRoutineView
shifts = WorkShift.objects.filter(date__year=2026,date__month=12)
assert shifts.count()==31, 'Декабрьский график не заполнен; проверьте учетные записи Елены и Екатерины'
assert shifts.get(date=date(2026,12,12)).manager_id==shifts.get(date=date(2026,12,1)).manager_id
assert shifts.get(date=date(2026,12,20)).manager_id==shifts.get(date=date(2026,12,4)).manager_id
user=get_user_model().objects.filter(is_active=True).first()
assert user is not None
request=APIRequestFactory().get('/api/crm/daily-routine/', {'date':'2026-12-03'})
force_authenticate(request,user)
response=DailyRoutineView.as_view()(request)
assert response.status_code==200 and len(response.data['tasks'])==4
assert response.data['tasks'][3]['target']==3
assert OfficeGoals.objects.filter(year=2026, month=12).exists(), 'Не найден план декабря'
assert MonthlyPlan.objects.filter(year=2026, month=12).exists(), 'Не найдены персональные планы декабря'
print('Проверено: план декабря, график на 31 день, замены 12 и 20 декабря, четыре ежедневные задачи.')
PY
for attempt in $(seq 1 20); do
  if curl --fail --silent --show-error --max-time 10 https://flypenza.ru/crm/dashboard >/dev/null; then
    echo 'Обновление запущено: https://flypenza.ru/crm/dashboard — обновите страницу через Ctrl+F5.'
    exit 0
  fi
  sleep 2
done
echo 'Обновление применено, но публичная проверка не прошла; проверьте логи frontend.' >&2
exit 1
