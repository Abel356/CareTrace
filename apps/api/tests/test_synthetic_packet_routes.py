import json
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from caretrace_api.main import create_app
from caretrace_api.settings import Settings
from caretrace_api.synthetic_demo import SyntheticDemoReceipt, create_synthetic_demo
from caretrace_api.synthetic_review import open_review_database
from fastapi.testclient import TestClient
from httpx import Response
from pydantic import SecretStr
from sqlalchemy import text

PATH = "/api/v1/synthetic/ipac/packet"
APPROVAL_PATH = f"{PATH}/approval"
MARKDOWN_PATH = f"{PATH}/markdown"
PACKET_PATHS = (PATH, APPROVAL_PATH, MARKDOWN_PATH)


@pytest.fixture
def prepared_demo(tmp_path: Path) -> tuple[Path, SyntheticDemoReceipt]:
    path = tmp_path / "packet #1.sqlite"
    return path, create_synthetic_demo(path)


@pytest.fixture
def packet_client(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
) -> Iterator[TestClient]:
    settings = Settings(environment="test", synthetic_packet_database=prepared_demo[0])
    with TestClient(create_app(settings), base_url="http://localhost") as client:
        yield client


def packet_scope(receipt: SyntheticDemoReceipt) -> dict[str, str]:
    return {
        "tenant_id": str(receipt.tenant_id),
        "assessment_id": str(receipt.original_assessment_id),
    }


def assert_not_found(response: Response) -> None:
    assert response.status_code == 404
    assert response.headers["Cache-Control"] == "no-store"
    assert "Content-Disposition" not in response.headers
    assert response.json() == {
        "error": {"code": "http_404", "message": "Not Found"},
        "request_id": response.headers["X-Request-ID"],
    }


def change_saved_evidence(path: Path, *statements: str) -> None:
    database = open_review_database(path, read_only=False)
    try:
        with database.engine.begin() as connection:
            for statement in statements:
                connection.execute(text(statement))
    finally:
        database.dispose()


def run_packet_cli(path: Path, scope: dict[str, str], *arguments: str) -> bytes:
    return subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "caretrace_api.synthetic_checklist",
            "--database",
            str(path),
            "--tenant-id",
            scope["tenant_id"],
            "--assessment-id",
            scope["assessment_id"],
            *arguments,
        ],
        check=True,
        capture_output=True,
        timeout=15,
    ).stdout


@pytest.fixture
def approved_demo(prepared_demo: tuple[Path, SyntheticDemoReceipt]) -> str:
    path, receipt = prepared_demo
    reviewer = str(uuid4())
    run_packet_cli(
        path,
        packet_scope(receipt),
        "approve-packet",
        "--content-sha256",
        receipt.content_sha256,
        "--reviewer-id",
        reviewer,
        "--reason",
        "Verified the synthetic packet and retained citation.",
    )
    return reviewer


def test_preview_matches_cli_without_changing_database(
    prepared_demo: tuple[Path, SyntheticDemoReceipt], packet_client: TestClient
) -> None:
    path, receipt = prepared_demo
    original_bytes = path.read_bytes()
    scope = packet_scope(receipt)
    cli = run_packet_cli(path, scope, "draft-packet")
    response = packet_client.get(PATH, params=scope)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body == json.loads(cli)
    assert body["status"] == "provisional"
    assert body["content_sha256"] == receipt.content_sha256
    assert path.read_bytes() == original_bytes


def test_approval_matches_cli_without_changing_database(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
    approved_demo: str,
    packet_client: TestClient,
) -> None:
    path, demo = prepared_demo
    original_bytes = path.read_bytes()
    scope = packet_scope(demo)
    cli = run_packet_cli(path, scope, "show-packet-approval")
    response = packet_client.get(APPROVAL_PATH, params=scope)

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    body = response.json()
    assert body == json.loads(cli)
    approval = body["packet"]["approval"]
    event = body["audit_event"]
    assert approval["packet_sha256"] == demo.content_sha256
    assert approval["review"]["reviewer_id"] == event["actor_id"] == approved_demo
    assert approval["review"]["reviewed_at"] == event["occurred_at"]
    assert event["action"] == "export_approved" and event["sequence"] == 5
    assert event["subject_id"] == body["packet"]["content"]["id"]
    assert event["tenant_id"] == scope["tenant_id"]
    assert path.read_bytes() == original_bytes


@pytest.mark.usefixtures("approved_demo")
def test_markdown_download_matches_raw_cli_bytes_without_changing_database(
    prepared_demo: tuple[Path, SyntheticDemoReceipt], packet_client: TestClient
) -> None:
    path, demo = prepared_demo
    original_bytes = path.read_bytes()
    scope = packet_scope(demo)
    expected = run_packet_cli(path, scope, "export-packet")
    response = packet_client.get(MARKDOWN_PATH, params=scope)

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "text/markdown; charset=utf-8"
    assert response.headers["Content-Disposition"] == (
        'attachment; filename="approved-packet.md"'
    )
    assert response.headers["Cache-Control"] == "no-store"
    assert demo.content_sha256.encode() in response.content
    assert response.content == expected
    assert path.read_bytes() == original_bytes


@pytest.mark.parametrize("route", [APPROVAL_PATH, MARKDOWN_PATH])
def test_packet_requires_a_saved_export_decision(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
    packet_client: TestClient,
    route: str,
) -> None:
    path, demo = prepared_demo
    original_bytes = path.read_bytes()
    scope = packet_scope(demo)
    assert packet_client.get(PATH, params=scope).status_code == 200
    assert_not_found(packet_client.get(route, params=scope))
    assert path.read_bytes() == original_bytes


@pytest.mark.parametrize("foreign_key", ["tenant_id", "assessment_id"])
def test_preview_refuses_other_tenants_and_assessments(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
    packet_client: TestClient,
    foreign_key: str,
) -> None:
    scope = packet_scope(prepared_demo[1])
    scope[foreign_key] = str(uuid4())
    assert_not_found(packet_client.get(PATH, params=scope))


@pytest.mark.usefixtures("approved_demo")
@pytest.mark.parametrize("route", [APPROVAL_PATH, MARKDOWN_PATH])
@pytest.mark.parametrize("foreign_key", ["tenant_id", "assessment_id"])
def test_approved_packet_refuses_other_tenants_and_assessments(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
    packet_client: TestClient,
    foreign_key: str,
    route: str,
) -> None:
    path, demo = prepared_demo
    original_bytes = path.read_bytes()
    scope = packet_scope(demo)
    scope[foreign_key] = str(uuid4())
    assert_not_found(packet_client.get(route, params=scope))
    assert path.read_bytes() == original_bytes


@pytest.mark.usefixtures("approved_demo")
@pytest.mark.parametrize("route", [APPROVAL_PATH, MARKDOWN_PATH])
def test_approved_packet_refuses_a_digest_for_an_older_draft(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
    packet_client: TestClient,
    route: str,
) -> None:
    path, demo = prepared_demo
    change_saved_evidence(
        path,
        "UPDATE checklist_items SET payload = "
        "json_set(payload, '$.description', 'Edited synthetic request.')",
    )

    edited_bytes = path.read_bytes()
    scope = packet_scope(demo)
    preview = packet_client.get(PATH, params=scope)
    assert preview.status_code == 200
    assert preview.json()["content_sha256"] != demo.content_sha256
    assert_not_found(packet_client.get(route, params=scope))
    assert path.read_bytes() == edited_bytes


@pytest.mark.usefixtures("approved_demo")
@pytest.mark.parametrize("route", [APPROVAL_PATH, MARKDOWN_PATH])
@pytest.mark.parametrize(
    ("trigger", "change"),
    [
        pytest.param(
            "DROP TRIGGER audit_events_no_delete",
            "DELETE FROM audit_events WHERE action = 'export_approved'",
            id="missing-event",
        ),
        pytest.param(
            "DROP TRIGGER audit_events_no_update",
            "UPDATE audit_events SET actor_id = tenant_id WHERE action = 'export_approved'",
            id="conflicting-reviewer",
        ),
    ],
)
def test_approved_packet_requires_matching_audit_evidence(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
    packet_client: TestClient,
    trigger: str,
    change: str,
    route: str,
) -> None:
    path, demo = prepared_demo
    change_saved_evidence(path, trigger, change)
    changed_bytes = path.read_bytes()
    scope = packet_scope(demo)
    assert packet_client.get(PATH, params=scope).status_code == 200
    assert_not_found(packet_client.get(route, params=scope))
    assert path.read_bytes() == changed_bytes


@pytest.mark.parametrize("route", PACKET_PATHS)
@pytest.mark.parametrize("case", ["missing", "bad_uuid", "duplicate", "database_path"])
def test_packet_routes_accept_only_one_well_formed_id_per_query_key(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
    packet_client: TestClient,
    route: str,
    case: str,
) -> None:
    scope = packet_scope(prepared_demo[1])
    if case == "missing":
        scope.pop("assessment_id")
    if case == "bad_uuid":
        scope["tenant_id"] = "invalid"
    params = list(scope.items())
    if case == "duplicate":
        params.append(("tenant_id", scope["tenant_id"]))
    if case == "database_path":
        params.append(("database_path", str(prepared_demo[0])))
    response = packet_client.get(route, params=params)
    assert response.status_code == 422
    assert response.json() == {
        "error": {"code": "invalid_request", "message": "Request validation failed"},
        "request_id": response.headers["X-Request-ID"],
    }


@pytest.mark.usefixtures("approved_demo")
@pytest.mark.parametrize("empty_setting", [False, True])
def test_packet_routes_require_a_server_configured_database(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    empty_setting: bool,
) -> None:
    path, receipt = prepared_demo
    monkeypatch.chdir(tmp_path)
    key = "CARETRACE_SYNTHETIC_PACKET_DATABASE"
    monkeypatch.delenv(key, raising=False)
    if empty_setting:
        monkeypatch.setenv(key, "")
    scope = packet_scope(receipt)
    settings = Settings(environment="development")
    with TestClient(create_app(settings), base_url="http://localhost") as client:
        paths = client.get("/openapi.json").json()["paths"]
        for route in PACKET_PATHS:
            assert_not_found(client.get(route, params=scope))
            assert route not in paths

    monkeypatch.setenv(key, str(path))
    settings = Settings(environment="development")
    with TestClient(create_app(settings), base_url="http://localhost") as client:
        paths = client.get("/openapi.json").json()["paths"]
        for route in PACKET_PATHS:
            assert client.get(route, params=scope).status_code == 200
            assert route in paths
        response = paths[MARKDOWN_PATH]["get"]["responses"]["200"]
        assert response["content"] == {"text/markdown": {"schema": {"type": "string"}}}


@pytest.mark.usefixtures("approved_demo")
def test_packet_routes_stay_disabled_in_production(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
) -> None:
    path, receipt = prepared_demo
    settings = Settings(
        environment="production",
        allowed_hosts=("localhost",),
        database_url=SecretStr("postgresql+psycopg://db.example.test/caretrace"),
        synthetic_packet_database=path,
    )
    app = create_app(settings)
    paths = app.openapi()["paths"]
    with TestClient(app, base_url="http://localhost") as client:
        for route in PACKET_PATHS:
            assert route not in paths
            assert_not_found(client.get(route, params=packet_scope(receipt)))


@pytest.mark.usefixtures("approved_demo")
@pytest.mark.parametrize("route", [PATH, MARKDOWN_PATH])
@pytest.mark.parametrize(
    ("trigger", "change"),
    [
        pytest.param(
            "DROP TRIGGER audit_events_no_delete",
            "DELETE FROM audit_events WHERE action = 'evidence_reviewed'",
            id="missing-review",
        ),
        pytest.param(
            "DROP TRIGGER source_sections_immutable",
            "UPDATE source_sections SET text = 'altered evidence'",
            id="altered-quote",
        ),
    ],
)
def test_packet_refuses_unverifiable_saved_evidence(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
    packet_client: TestClient,
    trigger: str,
    change: str,
    route: str,
) -> None:
    path, receipt = prepared_demo
    change_saved_evidence(path, trigger, change)

    changed_bytes = path.read_bytes()
    assert_not_found(packet_client.get(route, params=packet_scope(receipt)))
    assert path.read_bytes() == changed_bytes


@pytest.mark.parametrize("route", PACKET_PATHS)
@pytest.mark.parametrize("contents", [None, b"", b"invalid SQLite database"])
def test_packet_routes_report_unavailable_database_without_exposing_its_path(
    tmp_path: Path,
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
    route: str,
    contents: bytes | None,
) -> None:
    path = tmp_path / "unavailable.sqlite"
    if contents is not None:
        path.write_bytes(contents)
    settings = Settings(environment="test", synthetic_packet_database=path)
    with TestClient(create_app(settings), base_url="http://localhost") as client:
        response = client.get(route, params=packet_scope(prepared_demo[1]))
    assert response.status_code == 503
    assert response.json() == {
        "error": {"code": "http_503", "message": "Service Unavailable"},
        "request_id": response.headers["X-Request-ID"],
    }
    if contents is None:
        assert not path.exists()
    else:
        assert path.read_bytes() == contents


@pytest.mark.parametrize("route", PACKET_PATHS)
def test_packet_routes_expose_only_get(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
    packet_client: TestClient,
    route: str,
) -> None:
    path, receipt = prepared_demo
    original_bytes = path.read_bytes()
    response = packet_client.post(route, params=packet_scope(receipt))
    assert response.status_code == 405
    assert response.headers["Allow"] == "GET"
    assert path.read_bytes() == original_bytes
