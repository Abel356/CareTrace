import json
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from caretrace_api import public_ipac
from caretrace_api.main import create_app
from caretrace_api.settings import Settings
from caretrace_api.synthetic_coverage import PolicyExample
from fastapi.testclient import TestClient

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
