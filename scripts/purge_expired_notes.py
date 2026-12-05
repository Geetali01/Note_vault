
from app.database import SessionLocal
from app.services.note_service import purge_expired_trash


def main() -> None:
    with SessionLocal() as db:
        deleted_count = purge_expired_trash(db)

    print(f"Permanently deleted {deleted_count} expired notes.")


if __name__ == "__main__":
    main()
