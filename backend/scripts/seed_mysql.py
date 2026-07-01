from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.infrastructure.mysql.models import ContentClaim, FeatureFlag, TaskCatalog
from app.infrastructure.mysql.seeds import (
    content_claim_seed_rows,
    feature_flag_seed_rows,
    task_seed_rows,
)


def upsert_rows(session: Session, model: type, rows: list[dict[str, object]], update_fields: list[str]) -> None:
    if not rows:
        return
    statement = insert(model).values(rows)
    update_values = {field: getattr(statement.inserted, field) for field in update_fields}
    session.execute(statement.on_duplicate_key_update(**update_values))


def main() -> None:
    settings = get_settings()
    engine = create_engine(settings.mysql_url, pool_pre_ping=True)
    with Session(engine) as session:
        upsert_rows(
            session,
            TaskCatalog,
            task_seed_rows(),
            ["domain", "status", "metadata_json"],
        )
        upsert_rows(
            session,
            FeatureFlag,
            feature_flag_seed_rows(),
            ["enabled", "description", "config_json"],
        )
        upsert_rows(
            session,
            ContentClaim,
            content_claim_seed_rows(),
            ["body", "disclaimer", "status"],
        )
        session.commit()


if __name__ == "__main__":
    main()
