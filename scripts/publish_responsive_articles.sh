#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
COMPOSE_FILE="docker-compose.prod.yml"
# Build while the current frontend continues serving traffic. No DB changes.
docker compose -f "$COMPOSE_FILE" build frontend
docker compose -f "$COMPOSE_FILE" up -d --no-deps frontend
PAGE_FILE="$(mktemp)"
trap 'rm -f "$PAGE_FILE"' EXIT
for attempt in $(seq 1 20); do
  if curl --fail --silent --show-error --max-time 15 \
      https://flypenza.ru/blog/gde-otdohnut-v-dekabre -o "$PAGE_FILE" \
    && python3 - "$PAGE_FILE" <<'PY'
from pathlib import Path
import sys
body = Path(sys.argv[1]).read_text()
assert 'data-responsive-article="v1"' in body, 'Новый шаблон еще не доступен'
PY
  then
    curl --fail --silent --show-error --max-time 15 https://flypenza.ru/blog/article-responsive.css >/dev/null
    echo 'Адаптивный шаблон статей опубликован. Обновите страницу через Ctrl+F5.'
    exit 0
  fi
  sleep 2
done
echo 'Frontend обновлен, но публичная проверка пока не прошла. Проверьте docker compose -f docker-compose.prod.yml logs --tail=50 frontend' >&2
exit 1
