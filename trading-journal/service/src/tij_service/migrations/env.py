"""Entorno de Alembic. La conexión cifrada siempre la entrega `database.migrate`."""

from alembic import context

context.configure(connection=context.config.attributes["connection"])
with context.begin_transaction():
    context.run_migrations()
