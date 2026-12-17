# Audit Storage

MySQL stores parsed access and error events. The application does not store raw
access lines or DNS events. The local SQLite control database stores login
users, runtime settings, collector cursors, and encrypted connection settings.

Provision MySQL and apply `sql/schema.sql` before starting the service. On an
existing installation, apply the schema again before upgrading to create
`audit_error_events`. The installer does not manage SQL migrations. Back up
the database before an upgrade and use an administrative connection to apply
the schema.

If MySQL is unavailable, audit queries return HTTP 503. The settings and
system pages report the failure. The collector retries without advancing
the saved offset beyond events it has written. Keep the source logs available
until the collector has caught up.

## Upgrading from memory or D1

An existing memory setting is interpreted as MySQL. Configure the MySQL
connection before upgrading and verify that both access and error events
arrive after the service starts. Old memory-only events expire on restart.

Export any D1 history you need using the previous release, then switch the
previous release to MySQL and verify access ingestion before upgrading.
Update the environment for the API and any separate collector. This upgrade
does not transfer D1 history. It rejects an active D1 configuration.

## Redis
Redis is an optional cache and realtime aggregation dependency, not the source
of truth. Fresh systemd installation disables it. Enabling it is an operator
decision and requires separate security, persistence, and capacity controls.

Never point two collectors at the same Xray logs unless the chosen storage
contract explicitly supports duplicate ingestion and coordinated offsets.
