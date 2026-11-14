# ADR-002: SQLite by default, PostgreSQL optional

Status: accepted

## Context

The workload is read-mostly and single-process: about 150 small documents, a few thousand claims and
relations, and one writer during ingestion. Evaluators should be able to run the project on a fresh
machine with no services.

## Decision

SQLite is the default database. The connection is read from `DATABASE_URL` using `dj-database-url`,
so PostgreSQL is a configuration change and not a code change. Models avoid database-specific
features: JSON data uses the Django `JSONField`, and vectors are stored as bytes and loaded into a
NumPy matrix in memory.

Migrations are authored by one person only, to avoid migration conflicts when two people work in
parallel.

## Consequences

- Zero setup for evaluators; the test suite runs on an in-memory SQLite database.
- Concurrent writers are not a goal. Ingestion is a batch job.
- Running the suite against PostgreSQL is possible but is not part of the default checks.
