# Xray Audit

No-source-change Xray audit backend and admin frontend.

This repository is designed to be published independently from Xray-core. It consumes Xray runtime logs and does not require shipping Xray source code.

## What It Does

- Tails Xray access/error logs
- Parses access, DNS, and error events
- Stores structured events in memory by default, or in explicitly configured MySQL storage
- Caches realtime aggregates in Redis
- Serves APIs and Vue3 admin dashboard with FastAPI

## Layout

- `xray_audit/`: backend code (collector, API, auth, runtime config)
- `web_admin/`: Vue3 + TS admin frontend
- `sql/`: schema and migrations
- `deploy/`: nginx/systemd/logrotate examples
- `docker/`: Dockerfile and compose deployment
- `docs/`: handoff memory, SOP, compatibility contract
- `tests/`: backend tests

## Host Install (Wheel + systemd)

The intended fresh-host path is a release wheel, a versioned venv, and one
systemd API service with embedded collection:

```bash
curl -fsSLO https://raw.githubusercontent.com/hengji233/xray-audit/main/scripts/install.sh
sudo bash install.sh --version v0.2.0 --unattended
```

The installer verifies the wheel against release `SHA256SUMS`, installs under
`/opt/xray-audit/releases/<version>`, atomically updates `/opt/xray-audit/current`, generates secrets,
and runs a health check. It defaults to `memory`, disables Redis, and neither
installs nor initializes SQL. See [installation architecture](docs/INSTALLATION_ARCHITECTURE.md),
[updates](docs/UPDATE_ARCHITECTURE.md), [storage modes](docs/STORAGE_MODES.md),
and [secure configuration](docs/SECURE_CONFIGURATION.md).

Memory mode is process-local and bounded. Authentication, runtime settings, and
encrypted storage connection settings persist in the local control database;
audit events are discarded on restart until MySQL is activated.

## Quick Start (MySQL)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Set the blank database and auth secrets in .env.
# Keep AUDIT_STORAGE_BACKEND=mysql.
python -m xray_audit.init_db
python -m xray_audit.collector_runner
```

In another shell:

```bash
source .venv/bin/activate
python -m xray_audit.run_api
```

Build the Vue management frontend before opening the browser when authentication
is enabled. Without the build, management routes return HTTP 503 with build
instructions, while the API remains available. Deployments with authentication
disabled can use the built-in dashboard without building Vue.

```bash
cd web_admin
npm install
npm run build
```

## API Surface

- Auth/config:
  - `POST /api/v1/auth/login`
  - `POST /api/v1/auth/logout`
  - `GET /api/v1/auth/me`
  - `POST /api/v1/auth/change-password`
  - `GET /api/v1/config/schema`
  - `GET /api/v1/config/current`
  - `PUT /api/v1/config/current`
  - `GET /api/v1/config/history`
  - `GET /api/v1/storage/config`
  - `PUT /api/v1/storage/config`
  - `POST /api/v1/storage/test`
  - `POST /api/v1/storage/activate`
  - `GET /api/v1/storage/status`
- Audit:
  - `GET /api/v1/events/recent`
  - `GET /api/v1/events/query`
  - `GET /api/v1/errors/query`
  - `GET /api/v1/errors/summary`
  - `GET /api/v1/users/list`
  - `GET /api/v1/users/{email}/visits`
  - `GET /api/v1/domains/top`
  - `GET /api/v1/users/active`
  - `GET /api/v1/stats/summary`
  - `POST /api/v1/geoip/batch`
- Monitoring:
  - `GET /api/v1/health`
  - `GET /api/v1/metrics`

## Docker + GHCR Deployment

Primary release path is `ghcr.io/hengji233/xray-audit:<tag>`.

1) Clone and prepare env:

```bash
git clone https://github.com/hengji233/xray-audit.git
cd xray-audit/docker
cp ../.env.example .env
```

2) Set at least these values in `docker/.env`:

- `AUDIT_STORAGE_BACKEND` and the matching `AUDIT_MYSQL_*` values for MySQL
- `AUDIT_REDIS_URL`
- `AUDIT_AUTH_JWT_SECRET`
- `AUDIT_HOST_XRAY_LOG_DIR` (for example `/usr/local/x-ui`)

3) Start:

```bash
docker compose up -d
```

The Compose data volume persists the control database (users and settings).
Existing containers using the old in-memory control database cannot migrate that
state automatically. Memory-mode audit events remain ephemeral across restarts.
Ensure the container user can traverse and read the mounted Xray log files.

4) Upgrade:

```bash
docker compose pull
docker compose up -d
```

5) Rollback:

- Pin `XRAY_AUDIT_IMAGE=ghcr.io/hengji233/xray-audit:vX.Y.Z` in `docker/.env`
- Run `docker compose up -d`

## Database Migrations

If upgrading from a release using Cloudflare D1, follow the
[storage transition instructions](docs/STORAGE_MODES.md#upgrading-from-d1) first.

Run all required migrations before app upgrade:

```bash
mysql -uUSER -p DBNAME < sql/migrations/20260218_add_audit_access_indexes.sql
mysql -uUSER -p DBNAME < sql/migrations/20260218_add_geo_cache_table.sql
mysql -uUSER -p DBNAME < sql/migrations/20260218_add_error_and_job_state.sql
mysql -uUSER -p DBNAME < sql/migrations/20260219_add_auth_and_runtime_config.sql
mysql -uUSER -p DBNAME < sql/migrations/20260220_add_error_fulltext_index.sql
mysql -uUSER -p DBNAME < sql/migrations/20260221_add_admin_force_change_flag.sql
```

## CI/CD

- CI workflow: `.github/workflows/ci.yml`
  - `pytest -q`
  - frontend build (`npm install && npm run build`)
  - docs sensitivity gate
- Release workflow: `.github/workflows/release.yml`
  - trigger on tag `v*`
  - build frontend, then wheel and `SHA256SUMS`
  - attach wheel/checksum release assets
  - multi-arch image publish to GHCR
  - GitHub Release creation

## Standalone Snapshot Export (from monorepo)

If you are operating from `Xray-core/tools/xray_audit` and need a clean standalone repo snapshot:

```bash
mkdir -p ../xray-audit
rsync -av --delete tools/xray_audit/ ../xray-audit/
cd ../xray-audit
git init
git branch -M main
git add .
git commit -m "chore: bootstrap xray-audit from tools/xray_audit snapshot"
```

## Security Notes

- Do not commit real credentials into docs or `.env.example`.
- Keep production deployment pinned to version tags, not bare `latest`.
- Rotate bootstrap admin password after first login.

## Compatibility Contract

See `docs/XRAY_LOG_COMPAT.md`.

Compatibility is maintained using log fixtures and parser tests, not by shipping Xray source code.

## Maintainer Recovery

Start with [AI context](docs/AI_CONTEXT.md), then read the global/node memory
and validate `docs/MEMORY_INDEX.json`. The persistent requirements are:
independent Xray deployment, wheel+systemd distribution, default memory without
SQL installation, one embedded-collector API, and atomic verified updates with
rollback. The recovery protocol forbids recording real infrastructure
addresses or credentials.
