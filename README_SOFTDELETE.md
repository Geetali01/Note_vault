# Soft Delete for Notes

A note is active when `deleted_at` is NULL. Soft deletion stores a UTC
timestamp in this indexed column. The normal list, detail, and update
endpoints only query active notes owned by the signed-in user.

| Endpoint | Behavior |
| --- | --- |
| DELETE /notes/{id} | Moves an active note to Trash. |
| GET /notes/trash | Lists the caller's trashed notes newest first, with `deleted_at`. |
| POST /notes/{id}/restore | Clears `deleted_at` and returns the restored note. |
| DELETE /notes/{id}/permanent | Permanently removes one trashed note. |
| DELETE /notes/trash | Permanently removes all trashed notes owned by the caller. |

Restore and permanent delete return 409 for an active note and 404 for a
missing note or a note owned by another user. The fixed `/trash` routes
are registered before the routes that take a note ID.

`User.notes` and `Tag.notes` can load trashed rows. The current API does
not serialize those collections. Future endpoints that expose those
collections should apply the owner and active-note filters.

## Verification

- Applied, rolled back, and reapplied Alembic revision `d9536838b67b`
  on the separate MySQL database `notes_migration_test`.
- Confirmed the nullable column and its index after reapplying the migration.
- Ran `uv run --with pytest python -m pytest -q tests/test_soft_delete.py`.
  All three tests passed using isolated SQLite databases.