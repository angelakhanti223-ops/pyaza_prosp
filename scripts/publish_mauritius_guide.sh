#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
COMPOSE_FILE="docker-compose.prod.yml"
BACKUP_DIR="${SLETAT_BACKUP_DIR:-/opt/sletat-backups}"
SLUG="mavrikiy-kogda-ehat-gde-ostanovitsya"

# Build first: a failed build leaves the running website untouched.
docker compose -f "$COMPOSE_FILE" build backend

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
umask 077
BACKUP_FILE="$BACKUP_DIR/before-mauritius-$(date -u +%Y%m%d-%H%M%S)-$$.sql.gz"
docker compose -f "$COMPOSE_FILE" exec -T db sh -c \
  'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$BACKUP_FILE"
gzip -t "$BACKUP_FILE"
echo "Резервная копия БД: $BACKUP_FILE"

# The one-off container uses the new image and the existing shared media volume.
docker compose -f "$COMPOSE_FILE" run --rm --no-deps backend \
  python manage.py migrate articles --noinput
docker compose -f "$COMPOSE_FILE" up -d --no-deps backend

docker compose -f "$COMPOSE_FILE" exec -T backend python manage.py shell <<'PY'
from django.core.files.storage import default_storage
from articles.models import Article

article = Article.objects.get(slug='mavrikiy-kogda-ehat-gde-ostanovitsya')
assert article.status == 'published', 'Статья с таким адресом уже существует, но не опубликована'
assert 'mauritius-guide' in article.content, 'По этому адресу находится другая версия статьи; она сохранена'
assert default_storage.exists(article.featured_image.name), 'Не найдена обложка статьи'
for hotel in ('Mauricia', 'Victoria', 'Sugar Beach', 'Dinarobin', 'Constance'):
    assert hotel in article.content, f'В статье не найден отель: {hotel}'
assert article.content.count('<img ') == 9, 'В статье должны отображаться 9 изображений'
print('Статья и обложка проверены. ID:', article.pk)
PY

# Verify the public page after Gunicorn is ready; never report success on a login or 404 page.
PAGE_FILE="$(mktemp)"
trap 'rm -f "$PAGE_FILE"' EXIT
ARTICLE_URL="https://flypenza.ru/blog/$SLUG"
for attempt in $(seq 1 15); do
  if curl --fail --silent --show-error --max-time 12 "$ARTICLE_URL" -o "$PAGE_FILE" \
    && python3 - "$PAGE_FILE" <<'PY'
import sys
from pathlib import Path
body = Path(sys.argv[1]).read_text(encoding='utf-8')
required = ('mauritius-guide', 'Mauricia', 'Victoria', 'Sugar Beach', 'Dinarobin', 'Constance')
raise SystemExit(0 if all(text in body for text in required) else 1)
PY
  then
    echo "Опубликовано и проверено: $ARTICLE_URL"
    exit 0
  fi
  sleep 2
done
echo "Обновление применено, но публичная проверка пока не прошла: $ARTICLE_URL" >&2
exit 1
