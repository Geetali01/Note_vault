
from time import sleep
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


@dataclass(frozen=True)
class ApiContext:
    client: TestClient
    alice_headers: dict[str, str]
    bob_headers: dict[str, str]
    sessions: sessionmaker[Session]


@pytest.fixture
def api(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[ApiContext]:
    database_url = f"sqlite:///{tmp_path / 'notes_test.db'}"

    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv(
        "JWT_SECRET",
        "notevault-test-only-secret-32-bytes",
    )

    from app.core.security import create_access_token
    from app.database import Base, get_db
    from app.main import app
    from app.models.user import User

    engine: Engine = create_engine(database_url)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(
        connection: sqlite3.Connection,
        _record: Any,
    ) -> None:
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)

    sessions: sessionmaker[Session] = sessionmaker(bind=engine)

    with sessions() as db:
        alice = User(
            name="Alice",
            email="alice@example.com",
            hashed_password="unused",
        )
        bob = User(
            name="Bob",
            email="bob@example.com",
            hashed_password="unused",
        )

        db.add_all([alice, bob])
        db.commit()

        alice_headers = {
            "Authorization": f"Bearer {create_access_token(alice.id)}"
        }
        bob_headers = {
            "Authorization": f"Bearer {create_access_token(bob.id)}"
        }

    def test_db() -> Iterator[Session]:
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = test_db

    try:
        with TestClient(app) as client:
            yield ApiContext(
                client=client,
                alice_headers=alice_headers,
                bob_headers=bob_headers,
                sessions=sessions,
            )
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def create_note(
    client: TestClient,
    headers: dict[str, str],
) -> int:
    response = client.post(
        "/notes",
        headers=headers,
        json={"title": "Test note"},
    )

    assert response.status_code == 200, response.text
    return response.json()["id"]


def test_soft_delete_and_restore(api: ApiContext) -> None:
    client = api.client
    alice = api.alice_headers

    note_id = create_note(client, alice)
    url = f"/notes/{note_id}"

    deleted = client.delete(url, headers=alice)

    assert deleted.status_code == 204
    assert deleted.content == b""

    assert client.get("/notes", headers=alice).json() == []
    assert client.get(url, headers=alice).status_code == 404

    assert client.patch(
        url,
        headers=alice,
        json={"title": "Edit"},
    ).status_code == 404

    assert client.delete(url, headers=alice).status_code == 404

    trash = client.get("/notes/trash", headers=alice)

    assert trash.status_code == 200
    assert [note["id"] for note in trash.json()] == [note_id]
    assert datetime.fromisoformat(trash.json()[0]["deleted_at"])

    restored = client.post(
        f"{url}/restore",
        headers=alice,
    )

    assert restored.status_code == 200
    assert restored.json()["id"] == note_id

    active_notes = client.get("/notes", headers=alice).json()

    assert [note["id"] for note in active_notes] == [note_id]
    assert client.get("/notes/trash", headers=alice).json() == []

    assert client.post(
        f"{url}/restore",
        headers=alice,
    ).status_code == 409


def test_permanent_delete_and_ownership(api: ApiContext) -> None:
    from app.models.note import Note

    client = api.client
    alice = api.alice_headers
    bob = api.bob_headers

    note_id = create_note(client, alice)
    url = f"/notes/{note_id}"

    assert client.delete(
        f"{url}/permanent",
        headers=alice,
    ).status_code == 409

    assert client.delete(url, headers=alice).status_code == 204

    assert client.get("/notes/trash", headers=bob).json() == []
    assert client.get(url, headers=bob).status_code == 404

    assert client.post(
        f"{url}/restore",
        headers=bob,
    ).status_code == 404

    assert client.delete(
        f"{url}/permanent",
        headers=bob,
    ).status_code == 404

    assert client.delete(
        f"{url}/permanent",
        headers=alice,
    ).status_code == 204

    assert client.get("/notes/trash", headers=alice).json() == []

    with api.sessions() as db:
        assert db.get(Note, note_id) is None


def test_empty_trash_preserves_active_and_other_users_notes(
    api: ApiContext,
) -> None:
    from app.models.note import Note

    client = api.client
    alice = api.alice_headers
    bob = api.bob_headers

    active_id = create_note(client, alice)
    trashed_id = create_note(client, alice)
    bob_id = create_note(client, bob)

    assert client.delete(
        f"/notes/{trashed_id}",
        headers=alice,
    ).status_code == 204

    assert client.delete(
        f"/notes/{bob_id}",
        headers=bob,
    ).status_code == 204

    assert client.delete(
        "/notes/trash",
        headers=alice,
    ).status_code == 204

    assert client.get("/notes/trash", headers=alice).json() == []

    assert client.get(
        f"/notes/{active_id}",
        headers=alice,
    ).status_code == 200

    bob_trash = client.get(
        "/notes/trash",
        headers=bob,
    ).json()

    assert [note["id"] for note in bob_trash] == [bob_id]

    with api.sessions() as db:
        assert db.get(Note, trashed_id) is None


def test_trash_is_ordered_by_deletion_time(api: ApiContext) -> None:
    client = api.client
    alice = api.alice_headers

    first_id = create_note(client, alice)
    second_id = create_note(client, alice)
    third_id = create_note(client, alice)

    for note_id in [third_id, first_id, second_id]:
        response = client.delete(
            f"/notes/{note_id}",
            headers=alice,
        )
        assert response.status_code == 204
        sleep(0.01)

    trash = client.get("/notes/trash", headers=alice)

    assert trash.status_code == 200

    assert [note["id"] for note in trash.json()] == [
        second_id,
        first_id,
        third_id,
    ]

    deleted_at_values = [
        datetime.fromisoformat(note["deleted_at"])
        for note in trash.json()
    ]

    assert deleted_at_values == sorted(
        deleted_at_values,
        reverse=True,
    )


def test_purge_expired_trash(api: ApiContext) -> None:
    from app.models.note import Note
    from app.services.note_service import purge_expired_trash

    old_id = create_note(api.client, api.alice_headers)
    recent_id = create_note(api.client, api.alice_headers)
    active_id = create_note(api.client, api.alice_headers)

    cutoff = datetime.now(timezone.utc).replace(tzinfo=None)

    with api.sessions() as db:
        old_note = db.get(Note, old_id)
        recent_note = db.get(Note, recent_id)

        assert old_note is not None
        assert recent_note is not None

        old_note.deleted_at = cutoff - timedelta(days=31)
        recent_note.deleted_at = cutoff - timedelta(days=10)

        db.commit()

    with api.sessions() as db:
        deleted_count = purge_expired_trash(db)

    assert deleted_count == 1

    with api.sessions() as db:
        assert db.get(Note, old_id) is None

        recent_note = db.get(Note, recent_id)
        assert recent_note is not None
        assert recent_note.deleted_at is not None

        active_note = db.get(Note, active_id)
        assert active_note is not None
        assert active_note.deleted_at is None
