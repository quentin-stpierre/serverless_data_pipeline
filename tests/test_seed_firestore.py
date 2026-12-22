"""Unit tests for the Firestore seed migration script."""

from __future__ import annotations

from scripts.seed_firestore_from_tfvars import build_seed_documents, seed_firestore


class _FakeSnap:
    def __init__(self, exists: bool):
        self.exists = exists


class _FakeDocRef:
    def __init__(self, store: dict, key: str):
        self._store = store
        self._key = key

    def get(self):
        return _FakeSnap(self._key in self._store)

    def set(self, payload: dict):
        self._store[self._key] = payload


class _FakeCollection:
    def __init__(self, store: dict):
        self._store = store

    def document(self, key: str):
        return _FakeDocRef(self._store, key)


class _FakeClient:
    def __init__(self):
        self.store: dict = {}

    def collection(self, name: str):
        return _FakeCollection(self.store)


def test_only_canada_is_seeded_and_guatemala_searches_are_purged():
    docs = build_seed_documents()
    assert list(docs.keys()) == ["canada"]
    assert "madrid_guatemala" not in docs
    assert "poland_guatemala" not in docs
    assert docs["canada"]["origin"] == "BRU"
    assert docs["canada"]["destination"] == "YUL"
    assert docs["canada"]["target_price"] == 550.0
    assert docs["canada"]["owner_email"] == "quentin.st-pierre@devoteam.com"


def test_seed_firestore_dry_run_and_idempotency():
    client = _FakeClient()

    dry = seed_firestore(client, execute=False)
    assert dry == {"canada": "would_create"}
    assert client.store == {}

    created = seed_firestore(client, execute=True)
    assert created == {"canada": "created"}
    assert "canada" in client.store

    skipped = seed_firestore(client, execute=True, overwrite=False)
    assert skipped == {"canada": "skipped_existing"}

    overwritten = seed_firestore(client, execute=True, overwrite=True)
    assert overwritten == {"canada": "overwritten"}
