from sqlalchemy import text

from src.config.database import Base, engine
from src.models import account, audit, dataset, drying, review, run  # noqa: F401


def bootstrap():
    Base.metadata.create_all(engine)
    if engine.dialect.name == 'postgresql':
        # Existing deployments predate the per-order drying-model snapshot column.
        with engine.begin() as connection:
            connection.execute(text('ALTER TABLE analysis_runs ADD COLUMN IF NOT EXISTS drying JSON'))
