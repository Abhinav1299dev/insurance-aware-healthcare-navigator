# 0006: SQLite for development, PostgreSQL in deployment, Alembic migrations

**Status:** accepted

**Decision.** The data layer uses SQLAlchemy models, with SQLite locally and PostgreSQL in Docker. SQLite enforces
foreign keys, as PostgreSQL does. Alembic manages the schema and runs when the app starts. Databases created before
migrations existed are stamped at the baseline revision. Deleting a policy cascades to its recommendations and
feedback.

**Consequences.** Schema changes are reviewed, versioned and reversible. Every model change needs a migration, and
a test fails if the models and migrations differ.
