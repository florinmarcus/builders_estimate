#!/usr/bin/env bash
# Make a fresh local Odoo 19 Community trial database (mock data only).
# Needs: Odoo source in $ODOO_SRC, a venv in $ODOO_VENV, Postgres 16, and odoo.conf (see architecture/trial.md).
set -euo pipefail
ODOO_SRC=${ODOO_SRC:-/opt/trial/odoo}
ODOO_VENV=${ODOO_VENV:-/opt/trial/venv-odoo}
CONF=${ODOO_CONF:-/opt/trial/odoo.conf}
DB=${ODOO_DB:-trial}
MODULES=base,l10n_uk,sale_management,purchase,project,hr_timesheet,sale_timesheet,sale_project,project_purchase,project_account,account,mrp
dropdb -U odoo -h localhost -w --if-exists "$DB"  # needs PGPASSWORD or ~/.pgpass for the local trial role
"$ODOO_VENV/bin/python" "$ODOO_SRC/odoo-bin" -c "$CONF" -d "$DB" -i "$MODULES" --without-demo=True \
  --load-language=en_GB --stop-after-init --no-http
# Then start the server and run odoo_company.py: a second company in GB gets the UK chart (l10n_uk) on creation.
