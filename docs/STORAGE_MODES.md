# Storage Modes

## Memory
`memory` is the fresh systemd installation default. It requires no SQL server,
credentials, schema initialization, or migration command. It is intended for a
small single-node deployment and the default one-API topology.

Access events are held in a bounded, thread-safe ring buffer and are lost on
process restart. DNS and unknown access-log lines are not stored. Error events
always use a separate bounded process-local ring buffer, regardless of the
selected access backend. The local SQLite control database persists login users,
runtime settings, collector cursors, and encrypted backend credentials, but
never audit events.

## MySQL
MySQL is an explicitly configured persistent access-log mode. Operators provision
the server, credentials, schema, migrations, backups, and availability. The
host installer never installs MySQL and never invokes `xray-audit-initdb`.
The settings page can save an encrypted password, test connectivity, and
activate MySQL after explicit confirmation. It does not create the database or
run schema migrations automatically. Version 0.2.0 uses one compact
`audit_access_events` table, stores no raw log text, and defaults to 30-day
retention. DNS, unknown, and error events are never written to MySQL.

## Upgrading from D1

Before upgrading a deployment using D1, export any history you need from
Cloudflare and keep the export separately. On the previous app release, switch
the active backend to MySQL or memory and verify ingestion. Update
AUDIT_STORAGE_BACKEND in the deployment environment as well, including for any
standalone collector. Remove the old gateway environment variables after the
switch. The backend switch does not import historical events into MySQL.

The new release refuses to start with D1 as the effective active backend. A
pending D1 configuration is ignored. The upgrade does not modify the remote
Worker or database.

## Redis
Redis is an optional cache and realtime aggregation dependency, not the source
of truth. Fresh systemd installation disables it. Enabling it is an operator
decision and requires separate security, persistence, and capacity controls.

Never point two collectors at the same Xray logs unless the chosen storage
contract explicitly supports duplicate ingestion and coordinated offsets.
