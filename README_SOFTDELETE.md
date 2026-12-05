# Soft Delete for Notes

## Overview

Implemented soft-delete functionality for the Notes API using FastAPI, SQLAlchemy and Alembic.

A note is considered active when `deleted_at` is `NULL`. When a note is deleted, the current UTC timestamp is stored in this nullable, indexed column instead of physically removing the database row. The column has no default value, so existing notes remain active.

## API Behaviour

| Method | Endpoint | Behaviour |
|---|---|---|
| GET | `/notes` | Lists active notes only. |
| GET | `/notes/{id}` | Retrieves an active note. |
| PATCH | `/notes/{id}` | Updates an active note. |
| DELETE | `/notes/{id}` | Moves an active note to Trash. |
| GET | `/notes/trash` | Lists the user's trashed notes, newest first, including `deleted_at`. |
| POST | `/notes/{id}/restore` | Restores a trashed note by clearing `deleted_at`. |
| DELETE | `/notes/{id}/permanent` | Permanently deletes one trashed note. |
| DELETE | `/notes/trash` | Permanently deletes all trashed notes belonging to the user. |

## Ownership and Error Handling

All note operations are scoped to the authenticated user's ID. Users cannot retrieve, restore or permanently delete another user's notes.

- **204:** Successful deletion operations.
- **404:** Note does not exist, belongs to another user, or is unavailable because it is already deleted.
- **409:** Restore or permanent deletion is attempted on an active note.

`User.notes` and `Tag.notes` relationships can still load trashed rows because SQLAlchemy relationship loading does not automatically apply the active-note filter. The current API does not serialize these collections. Future endpoints exposing them should explicitly filter by ownership and active status.

## Database Migration

The `deleted_at` column and its index are managed through Alembic.

Apply the migration:

```bash
uv run alembic upgrade head
```

Rollback the migration:

```bash
uv run alembic downgrade -1
```

## Testing

Automated tests are located in `tests/test_soft_delete.py`.

The tests use isolated temporary SQLite databases with foreign-key enforcement enabled, keeping test data separate from the development database.

Run the test suite:

```bash
uv run pytest -v
```

The test suite covers soft deletion, active-note filtering, trash listing, restoration, permanent deletion, ownership restrictions and emptying Trash.