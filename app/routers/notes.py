
from fastapi import APIRouter, Response, status

from app.core.deps import CurrentUser
from app.database import SessionDep
from app.models.note import Note
from app.schemas import NoteCreate, NoteRead, NoteTrashRead, NoteUpdate
from app.services import note_service


router = APIRouter(prefix="/notes", tags=["notes"])


@router.get("", response_model=list[NoteRead])
def list_notes(
    db: SessionDep,
    user: CurrentUser,
) -> list[Note]:
    return note_service.list_notes(db, user)


@router.post("", response_model=NoteRead)
def create_note(
    payload: NoteCreate,
    db: SessionDep,
    user: CurrentUser,
) -> Note:
    return note_service.create_note(db, user, payload)


@router.get("/trash", response_model=list[NoteTrashRead])
def list_trashed_notes(
    db: SessionDep,
    user: CurrentUser,
) -> list[Note]:
    return note_service.list_trashed_notes(db, user)


@router.delete("/trash", status_code=status.HTTP_204_NO_CONTENT)
def empty_trash(
    db: SessionDep,
    user: CurrentUser,
) -> Response:
    note_service.empty_trash(db, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{note_id}", response_model=NoteRead)
def get_note(
    note_id: int,
    db: SessionDep,
    user: CurrentUser,
) -> Note:
    return note_service.get_owned_note(db, user, note_id)


@router.patch("/{note_id}", response_model=NoteRead)
def update_note(
    note_id: int,
    payload: NoteUpdate,
    db: SessionDep,
    user: CurrentUser,
) -> Note:
    return note_service.update_note(db, user, note_id, payload)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(
    note_id: int,
    db: SessionDep,
    user: CurrentUser,
) -> Response:
    note_service.delete_note(db, user, note_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{note_id}/restore", response_model=NoteRead)
def restore_note(
    note_id: int,
    db: SessionDep,
    user: CurrentUser,
) -> Note:
    return note_service.restore_note(db, user, note_id)


@router.delete(
    "/{note_id}/permanent",
    status_code=status.HTTP_204_NO_CONTENT,
)
def permanently_delete_note(
    note_id: int,
    db: SessionDep,
    user: CurrentUser,
) -> Response:
    note_service.permanently_delete_note(db, user, note_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
