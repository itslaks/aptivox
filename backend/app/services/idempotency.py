from fastapi import Header
from sqlalchemy.orm import Session
from app.models import IdempotencyRecord


def get_cached_idempotent_response(
    db: Session,
    key: str | None,
    endpoint: str,
    user_id: str,
) -> dict | None:
    if not key:
        return None
    record = (
        db.query(IdempotencyRecord)
        .filter(
            IdempotencyRecord.key == key,
            IdempotencyRecord.endpoint == endpoint,
            IdempotencyRecord.user_id == user_id,
        )
        .first()
    )
    return record.response_body if record else None


def save_idempotent_response(
    db: Session,
    key: str | None,
    endpoint: str,
    user_id: str,
    response_body: dict,
    status_code: int = 200,
) -> None:
    if not key:
        return
    existing = db.query(IdempotencyRecord).filter(IdempotencyRecord.key == key).first()
    if existing:
        return
    db.add(
        IdempotencyRecord(
            key=key,
            endpoint=endpoint,
            user_id=user_id,
            status_code=status_code,
            response_body=response_body,
        )
    )
    db.commit()


def idempotency_header(x_idempotency_key: str | None = Header(default=None)) -> str | None:
    return x_idempotency_key
