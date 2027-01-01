"""Shared fixtures. Network access is blocked for the whole suite."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import requests

from openf1_telemetry.client import OpenF1Client
from tests.fakes import FakeSession, catalog_handler

FIXTURES = Path(__file__).parent / "fixtures"


def load_json(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*args, **kwargs):
        raise AssertionError("tests must not use the network")

    monkeypatch.setattr(requests.sessions.Session, "request", blocked)


@pytest.fixture
def catalog() -> dict:
    return {
        "sessions": load_json("sessions.json"),
        "drivers": load_json("drivers.json"),
        "laps": load_json("laps.json"),
        "stints": load_json("stints.json"),
        "pits": load_json("pits.json"),
    }


@pytest.fixture
def http(catalog: dict) -> FakeSession:
    return FakeSession(catalog_handler(catalog))


@pytest.fixture
def client(http: FakeSession) -> OpenF1Client:
    return OpenF1Client(session=http, timeout=5)
