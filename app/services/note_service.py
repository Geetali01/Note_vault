from fastapi import HTTPException, status
from sqlalchemy import Select,select
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.models.note import Note
from app.models.user import User
from app.schemas import NoteCreate,NoteUpdate

def _active_notes(user: User) -> Select[tuple[Note]]:
    return select(Note).where(
        Note.user_id == user.id,
        Note.deleted_at.is_(None),
    )



#REad
def get_owned_note(db: Session, user: User, note_id: int) -> Note:
    note = db.scalar(_active_notes(user).where(Note.id == note_id))
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found",
        )
    return note


def list_notes(db: Session, user: User) -> list[Note]:
    stmt = _active_notes(user).order_by(
        Note.is_pinned.desc(),
        Note.updated_at.desc(),
    )
    return list(db.scalars(stmt))


#in insomina we have json format data that was there in model_dump() to upload and create note
def create_note(db:Session,user: User,payload:NoteCreate)->Note:
    note=Note(**payload.model_dump(), user_id=user.id)
    db.add(note)
    db.commit()#any chnage we are doing do a commit
    db.refresh(note)#if any object creating make refresh so we can see updated database
    return note


#update
def update_note(db:Session,user: User,note_id:int,payload:NoteUpdate) -> Note:
    note=get_owned_note(db,user,note_id)
    changes=payload.model_dump(exclude_unset=True,exclude_none=True)
    for field,value in changes.items():
        setattr(note,field,value)

    db.commit()
    db.refresh(note)
    return note

#Delete
def delete_note(db: Session, user: User, note_id: int) -> None:
    note = get_owned_note(db, user, note_id)
    note.deleted_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()


def list_trashed_notes(db: Session, user: User) -> list[Note]:
    stmt = (
        select(Note)
        .where(
            Note.user_id == user.id,
            Note.deleted_at.is_not(None),
        )
        .order_by(Note.deleted_at.desc(), Note.id.desc())
    )
    return list(db.scalars(stmt))


def _get_trashed_note_for_update(
    db: Session, user: User, note_id: int
) -> Note:
    stmt = (
        select(Note)
        .where(Note.id == note_id, Note.user_id == user.id)
        .with_for_update()
    )
    note = db.scalar(stmt)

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

    return note


def restore_note(db: Session, user: User, note_id: int) -> Note:
    note = _get_trashed_note_for_update(db, user, note_id)
    note.deleted_at = None
    db.commit()
    db.refresh(note)
    return note

def permanently_delete_note(db: Session, user: User, note_id: int) -> None:
    note = _get_trashed_note_for_update(db, user, note_id)
    db.delete(note)
    db.commit()

def empty_trash(db: Session, user: User) -> None:
    stmt = (
        select(Note)
        .where(
            Note.user_id == user.id,
            Note.deleted_at.is_not(None),
        )
        .with_for_update()
    )

    for note in db.scalars(stmt):
        db.delete(note)

    db.commit()

