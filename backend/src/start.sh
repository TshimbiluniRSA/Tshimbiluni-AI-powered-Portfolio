#!/bin/sh
# Container entry point. Listens on $PORT when the host sets it (Render does),
# otherwise on 8000 as before. Set RUN_MIGRATIONS_ON_START=true on hosts with
# no separate release step, such as Render's free plan, to apply Alembic
# migrations before the server starts.
set -eu

if [ "${RUN_MIGRATIONS_ON_START:-false}" = "true" ]; then
  echo "Applying database migrations"
  alembic upgrade head
fi

exec uvicorn main:app --host 0.0.0.0 --port "${PORT:-8000}"
