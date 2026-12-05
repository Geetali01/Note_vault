# Soft Delete for Notes

## Design Decisions

Notes are soft-deleted using a nullable `deleted_at` column. A `NULL` value represents an active note, while a timestamp indicates that the note is in the trash. The column uses MySQL `DATETIME(6)` precision to preserve deletion ordering when multiple notes are deleted close together.

The implementation keeps business logic in `note_service.py`, with thin API routes. All note operations enforce user ownership.

## API Behaviour

- `DELETE /notes/{id}` moves an active note to trash.
- `GET /notes` and `GET /notes/{id}` return active notes only.
- `PATCH /notes/{id}` updates active notes only.
- `GET /notes/trash` lists the user's deleted notes, newest first.
- `POST /notes/{id}/restore` restores a trashed note.
- `DELETE /notes/{id}/permanent` permanently deletes a trashed note.
- `DELETE /notes/trash` permanently empties the user's trash.

Invalid operations return appropriate `404` or `409` responses.

## Relationship Leakage

The `User.notes` and `Tag.notes` ORM relationships can still load soft-deleted notes because SQLAlchemy relationships do not automatically apply the active-note filter. The API avoids exposing these collections directly. Any future endpoint serializing these relationships must explicitly filter using `deleted_at IS NULL`.

The previous `db.get(Note, note_id)` lookup also bypassed ownership and active-note filtering. Note retrieval now uses ownership-scoped queries, with an explicit option to include trashed notes for restore and permanent-delete operations.

## Testing and Migration

Tests use isolated temporary SQLite databases with foreign-key enforcement enabled. They cover deletion, filtering, restoration, permanent deletion, ownership, trash ordering, and emptying trash.

Run tests:

```bash
uv run pytest -v
```

Apply migrations:

```bash
uv run alembic upgrade head
```

## Bonus: Automatic Purging

The purge functionality permanently removes notes that have remained in the trash for more than 30 days. Active notes and recently deleted notes are preserved.

### Running the 30-day purge

Run the purge script from the project root:

```powershell
uv run python -m scripts.purge_expired_notes
```

The script permanently deletes notes that have been in the trash for more than 30 days.