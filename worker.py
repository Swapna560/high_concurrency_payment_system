"""Simple transactional-outbox worker.

Run with: python worker.py
Replace deliver_event() with a real broker publisher (RabbitMQ/Kafka) when deploying.
"""
import time
from datetime import datetime, timezone
from sqlalchemy import select
from app.database import SessionLocal
from app.models import OutboxEvent, DeadLetter


def deliver_event(event: OutboxEvent) -> None:
    # Demo delivery: log the event. A real implementation publishes to a broker.
    print(f"Publishing {event.event_type}: {event.payload}")


def run_worker():
    while True:
        with SessionLocal() as db:
            event = db.scalar(
                select(OutboxEvent)
                .where(OutboxEvent.processed_at.is_(None))
                .order_by(OutboxEvent.id)
                .with_for_update(skip_locked=True)
            )
            if event is None:
                time.sleep(2)
                continue

            try:
                deliver_event(event)
                event.processed_at = datetime.now(timezone.utc)
                db.commit()
            except Exception as exc:
                event.attempts += 1
                if event.attempts >= 5:
                    db.add(DeadLetter(
                        outbox_event_id=event.id,
                        event_type=event.event_type,
                        payload=event.payload,
                        failure_reason=str(exc),
                    ))
                    event.processed_at = datetime.now(timezone.utc)
                db.commit()


if __name__ == "__main__":
    run_worker()
