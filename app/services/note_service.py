
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.note import Note
from app.models.user import User
from app.schemas import NoteCreate, NoteUpdate


def _active_notes_statement(user: User):
    """Return a query for the user's active notes."""
    return select(Note).where(
        Note.user_id == user.id,
        Note.deleted_at.is_(None),
    )


def get_owned_note(
    db: Session,
    user: User,
    note_id: int,
) -> Note:
    """Retrieve an active note belonging to the user."""
    statement = _active_notes_statement(user).where(
        Note.id == note_id,
    )

    note = db.scalar(statement)

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found",
        )

    return note


def list_notes(db: Session, user: User) -> list[Note]:
    """List active notes, keeping pinned notes first."""
    statement = _active_notes_statement(user).order_by(
        Note.is_pinned.desc(),
        Note.updated_at.desc(),
    )

    return list(db.scalars(statement).all())


def create_note(
    db: Session,
    user: User,
    payload: NoteCreate,
) -> Note:
    """Create a note for the authenticated user."""
    note = Note(
        **payload.model_dump(),
        user_id=user.id,
    )

    db.add(note)
    db.commit()
    db.refresh(note)

    return note


def update_note(
    db: Session,
    user: User,
    note_id: int,
    payload: NoteUpdate,
) -> Note:
    """Update an active note belonging to the user."""
    note = get_owned_note(db, user, note_id)

    changes = payload.model_dump(
        exclude_unset=True,
        exclude_none=True,
    )

    for field, value in changes.items():
        setattr(note, field, value)

    db.commit()
    db.refresh(note)

    return note


def delete_note(
    db: Session,
    user: User,
    note_id: int,
) -> None:
    """Move an active note to trash."""
    note = get_owned_note(db, user, note_id)

    note.deleted_at = datetime.now(timezone.utc).replace(tzinfo=None)

    db.commit()


def list_trashed_notes(
    db: Session,
    user: User,
) -> list[Note]:
    """List trashed notes, newest deletion first."""
    statement = (
        select(Note)
        .where(
            Note.user_id == user.id,
            Note.deleted_at.is_not(None),
        )
        .order_by(
            Note.deleted_at.desc(),
            Note.id.desc(),
        )
    )

    return list(db.scalars(statement).all())


def restore_note(
    db: Session,
    user: User,
    note_id: int,
) -> Note:
    """Restore a trashed note."""
    statement = (
        select(Note)
        .where(
            Note.id == note_id,
            Note.user_id == user.id,
        )
        .with_for_update()
    )

    note = db.scalar(statement)

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found",
        )

    if note.deleted_at is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Note is not in the trash",
        )

    note.deleted_at = None

    db.commit()
    db.refresh(note)

    return note


def permanently_delete_note(
    db: Session,
    user: User,
    note_id: int,
) -> None:
    """Permanently delete a note only when it is in the trash."""
    statement = (
        select(Note)
        .where(
            Note.id == note_id,
            Note.user_id == user.id,
        )
        .with_for_update()
    )

    note = db.scalar(statement)

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found",
        )

    if note.deleted_at is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Active notes cannot be permanently deleted",
        )

    db.delete(note)
    db.commit()


def empty_trash(db: Session, user: User) -> None:
    """Permanently delete all trashed notes belonging to the user."""
    statement = (
        select(Note)
        .where(
            Note.user_id == user.id,
            Note.deleted_at.is_not(None),
        )
        .with_for_update()
    )

    trashed_notes = db.scalars(statement).all()

    for note in trashed_notes:
        db.delete(note)

    db.commit()


def purge_expired_trash(db: Session) -> int:
    """Permanently delete notes that have been in trash for over 30 days."""
    cutoff = (
        datetime.now(timezone.utc).replace(tzinfo=None)
        - timedelta(days=30)
    )

    statement = select(Note).where(
        Note.deleted_at.is_not(None),
        Note.deleted_at < cutoff,
    )

    expired_notes = db.scalars(statement).all()

    for note in expired_notes:
        db.delete(note)

    db.commit()

    return len(expired_notes)
