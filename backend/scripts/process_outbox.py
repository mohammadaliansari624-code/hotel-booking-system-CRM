from app.core.database import SessionLocal
from app.services.outbox import process_outbox_batch


def main():
    db = SessionLocal()
    try:
        print(process_outbox_batch(db, limit=100))
    finally:
        db.close()


if __name__ == "__main__":
    main()
