import logging

from sqlalchemy import inspect, text
from sqlalchemy.orm import sessionmaker

logger = logging.getLogger(__name__)


DISPOSITION_STATUS_DEFAULT = "pending"


def ensure_behavior_event_disposition_columns(session_factory: sessionmaker) -> None:
    """兼容已有数据库：补齐 behavior_events 的事件处置字段。"""
    db = session_factory()
    try:
        bind = db.get_bind()
        inspector = inspect(bind)

        if "behavior_events" not in inspector.get_table_names():
            return

        existing_columns = {col["name"] for col in inspector.get_columns("behavior_events")}
        dialect = (bind.dialect.name or "").lower()

        statements = []

        if "disposition_status" not in existing_columns:
            if dialect == "sqlite":
                statements.append("ALTER TABLE behavior_events ADD COLUMN disposition_status VARCHAR(20) DEFAULT 'pending'")
            else:
                statements.append(
                    "ALTER TABLE behavior_events ADD COLUMN disposition_status VARCHAR(20) NOT NULL DEFAULT 'pending'"
                )

        if "disposition_note" not in existing_columns:
            statements.append("ALTER TABLE behavior_events ADD COLUMN disposition_note TEXT")

        if "disposition_by" not in existing_columns:
            statements.append("ALTER TABLE behavior_events ADD COLUMN disposition_by INTEGER")

        if "disposition_at" not in existing_columns:
            if dialect == "sqlite":
                statements.append("ALTER TABLE behavior_events ADD COLUMN disposition_at DATETIME")
            else:
                statements.append("ALTER TABLE behavior_events ADD COLUMN disposition_at DATETIME NULL")

        for statement in statements:
            db.execute(text(statement))

        if statements:
            db.execute(
                text(
                    "UPDATE behavior_events "
                    "SET disposition_status = :status "
                    "WHERE disposition_status IS NULL OR disposition_status = ''"
                ),
                {"status": DISPOSITION_STATUS_DEFAULT},
            )

            index_names = {idx.get("name") for idx in inspector.get_indexes("behavior_events")}
            if "idx_behavior_events_disposition_status" not in index_names:
                db.execute(text("CREATE INDEX idx_behavior_events_disposition_status ON behavior_events(disposition_status)"))

            db.commit()
            logger.info("behavior_events 事件处置字段已完成自动补齐")
    except Exception as exc:
        db.rollback()
        logger.warning("自动补齐 behavior_events 处置字段失败: %s", exc)
    finally:
        db.close()
