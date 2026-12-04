#!/usr/bin/env bash
# Real first-start and state persistence check; only creates an isolated project.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
project="kw-compose-test-$$-$RANDOM"
export KW_PORT=0
compose=(docker compose --project-name "$project")
cleanup() { "${compose[@]}" down --volumes >/dev/null; }
trap cleanup EXIT

"${compose[@]}" up --build -d --wait --wait-timeout 90
"${compose[@]}" exec -T app python - <<'PY'
import os
import subprocess
from pathlib import Path

root = Path(os.environ['KUBERWEAVER_STATE_DIR'])
bootstrap = root / 'bootstrap-credentials.txt'
assert bootstrap.stat().st_mode & 0o777 == 0o600
password = next(line.split(':', 1)[1] for line in bootstrap.read_text().splitlines() if line.startswith('admin:'))
assert len(password) >= 32
subprocess.run(['kw', 'auth', 'login', '--username', 'admin'],
               env=dict(os.environ, KW_PASSWORD=password), check=True)
PY

# Recreate all containers while keeping the named volumes, not a second install.
"${compose[@]}" down
"${compose[@]}" up -d --wait --wait-timeout 90
"${compose[@]}" exec -T app kw --json auth whoami
"${compose[@]}" exec -T app python - <<'PY'
import json
import os
import urllib.request
from pathlib import Path
import psycopg

with urllib.request.urlopen('http://127.0.0.1:8088/readyz') as reply:
    report = json.load(reply)
assert report['checks']['database'] == {'backend': 'postgresql', 'status': 'ok'}
with psycopg.connect(Path(os.environ['KUBERWEAVER_DATABASE_URL_FILE']).read_text().strip()) as conn:
    assert conn.execute('SELECT rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname = current_user').fetchone() == (False, False, False)
print('Compose install and recreation verified with PostgreSQL.')
PY
