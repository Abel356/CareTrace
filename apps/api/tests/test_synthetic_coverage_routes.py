import json
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Literal

import pytest
from caretrace_api import public_ipac
from caretrace_api.main import create_app
from caretrace_api.settings import Settings
from caretrace_api.synthetic_coverage import PolicyExample
from fastapi.testclient import TestClient
from pydantic import SecretStr

PATH = "/api/v1/synthetic/ipac/coverage"


@pytest.fixture
def client() -> Iterator[TestClient]:
    settings = Settings(environment="test", enable_synthetic_coverage=True)
    with TestClient(create_app(settings), base_url="http://localhost") as client:
        yield client


@pytest.mark.parametrize("example", list(PolicyExample))
@pytest.mark.parametrize(
    ("as_of", "revision"), [("2025-06-30", "v28"), ("2025-07-01", "v29")]
)
def test_coverage_matches_cli_at_revision_changeover(
    client: TestClient, example: PolicyExample, as_of: str, revision: str
) -> None:
    cli = subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "caretrace_api.synthetic_coverage",
            "--as-of",
            as_of,
            "--example",
            example.value,
        ],
        check=True,
        capture_output=True,
        encoding="utf-8",
        timeout=15,
    )
    response = client.get(PATH, params={"example": example.value, "as_of": as_of})
    assert response.status_code == 200
    body = response.json()
    assert body == json.loads(cli.stdout)
    assert body["status"] == "assessed"
    assert body["source"]["version"]["version"] == revision


@pytest.mark.parametrize("as_of", ["2025-06-26", "2025-08-01"])
def test_coverage_abstains_on_uncovered_dates(client: TestClient, as_of: str) -> None:
    response = client.get(PATH, params={"example": "direct", "as_of": as_of})
    assert response.status_code == 200
    assert response.json() == {"status": "insufficient_evidence"}


def test_coverage_abstains_when_snapshot_verification_fails(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(public_ipac, "_SNAPSHOTS", (tmp_path,))
    response = client.get(PATH, params={"example": "direct", "as_of": "2025-06-30"})
    assert response.status_code == 200
    assert response.json() == {"status": "insufficient_evidence"}


@pytest.mark.parametrize(
    "query",
    [
        "as_of=2025-06-30",
        "example=direct",
        "as_of=2025-06-30&example=unlisted",
        "as_of=2025-02-29&example=direct",
        "as_of=0&example=direct",
        "as_of=2025-06-30T00:00:00Z&example=direct",
        "as_of=2025-06-30&example=direct&policy_text=synthetic-only",
        "as_of=2025-06-30&example=direct&example=partial",
        "as_of=2025-06-30&example=direct&as_of=2025-07-01",
    ],
)
def test_coverage_rejects_unsupported_query_inputs(
    client: TestClient, query: str
) -> None:
    response = client.get(f"{PATH}?{query}")
    assert response.status_code == 422
    assert response.json() == {
        "error": {"code": "invalid_request", "message": "Request validation failed"},
        "request_id": response.headers["X-Request-ID"],
    }


@pytest.mark.parametrize("environment", ["development", "test"])
@pytest.mark.parametrize("enabled", [False, True])
def test_coverage_requires_local_opt_in(
    environment: Literal["development", "test"],
    enabled: bool,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    flag = "CARETRACE_ENABLE_SYNTHETIC_COVERAGE"
    monkeypatch.delenv(flag, raising=False)
    if enabled:
        monkeypatch.setenv(flag, "true")
    settings = Settings(environment=environment, enable_public_ipac=True)
    with TestClient(create_app(settings), base_url="http://localhost") as client:
        response = client.get(PATH, params={"example": "direct", "as_of": "2025-06-30"})
        assert response.status_code == (200 if enabled else 404)


def test_coverage_is_excluded_from_production() -> None:
    settings = Settings(
        environment="production",
        allowed_hosts=("localhost",),
        database_url=SecretStr("postgresql+psycopg://db.example.test/caretrace"),
        enable_synthetic_coverage=True,
    )
    with TestClient(create_app(settings), base_url="http://localhost") as client:
        response = client.get(PATH, params={"example": "direct", "as_of": "2025-06-30"})
        assert response.status_code == 404


def test_coverage_is_read_only(client: TestClient) -> None:
    response = client.post(PATH, params={"example": "direct", "as_of": "2025-06-30"})
    assert response.status_code == 405
    assert response.headers["Allow"] == "GET"
