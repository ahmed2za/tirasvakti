#!/bin/sh
# Run once a day from cron: back up, erase old personal data, refill the demo.
set -eu
cd "$(dirname "$0")/.."
compose() { docker compose -f compose.yaml -f deploy/compose.prod.yaml "$@"; }

umask 077
mkdir -p backups
compose exec -T db pg_dump -U tirasvakti -Fc tirasvakti > "backups/tirasvakti-$(date +%F).dump"
find backups -name '*.dump' -mtime +7 -delete

compose exec -T api python -m tirasvakti.cli purge-personal-data
if grep -qx 'DEMO=true' .env; then
    compose exec -T api python -m tirasvakti.cli reset-demo
fi
