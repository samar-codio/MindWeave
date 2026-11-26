#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
./scripts/check_secrets.sh
if [ -f backend/manage.py ]; then
  (cd backend && PYTHON=python3; [ -x .venv/bin/python ] && PYTHON=.venv/bin/python; $PYTHON manage.py check && $PYTHON manage.py test)
fi
if [ -f frontend/package.json ]; then (cd frontend && npm run typecheck && npm run build); fi
echo "GATE PASSED"

