from alembic import context

from kalyps.db import Base, make_engine

url = context.config.get_main_option("sqlalchemy.url") or ""
engine = make_engine(url.removeprefix("sqlite:///"))  # type: ignore[arg-type]
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
    connection.commit()
engine.dispose()
