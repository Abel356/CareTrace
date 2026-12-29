"""Exercise the synthetic packet download from the repository root."""

import json
import os
import signal
import socket
import sqlite3
import subprocess
import sys
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, timedelta
from hashlib import sha256
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from typing import Literal
from uuid import uuid4

import httpx
from caretrace_api.synthetic_checklist import SyntheticPacketApprovalReceipt
from caretrace_api.synthetic_demo import SyntheticDemoReceipt


def run_cli(module: str, *arguments: str) -> bytes:
    return subprocess.check_output(
        [sys.executable, "-m", module, *arguments], timeout=30
    )


@contextmanager
def unchanged_database(database: Path, phase: str) -> Iterator[None]:
    before = sha256(database.read_bytes()).digest()
    try:
        yield
    finally:
        if sha256(database.read_bytes()).digest() != before:
            raise RuntimeError(f"SQLite changed during {phase}")


@contextmanager
def loopback_server(
    command: list[str], environment: dict[str, str]
) -> Iterator[tuple[str, subprocess.Popen[bytes]]]:
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    process = subprocess.Popen(
        [*command, "--port", str(port)],
        env={**os.environ, **environment},
        stdin=subprocess.DEVNULL,
        start_new_session=os.name != "nt",
    )
    try:
        yield f"http://127.0.0.1:{port}", process
    finally:
        if sys.platform == "win32":
            if process.poll() is None:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    timeout=10,
                    check=True,
                )
        else:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            if sys.platform == "win32":
                process.kill()
            else:
                os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=10)


def first_response(
    client: httpx.Client, url: str, process: subprocess.Popen[bytes]
) -> httpx.Response:
    deadline = monotonic() + 45
    while process.poll() is None and monotonic() < deadline:
        try:
            return client.get(url, timeout=45)
        except httpx.ConnectError:
            sleep(0.1)
    raise RuntimeError(
        f"Service did not start for {url} (exit status {process.poll()})"
    )


def require_refusal(response: httpx.Response, phase: str) -> None:
    if (
        response.status_code != 404
        or response.text != "No verified approval matches this packet."
        or "content-disposition" in response.headers
    ):
        raise RuntimeError(
            f"Expected download refusal {phase}, got HTTP {response.status_code}"
        )


def approve_and_export(
    database: Path, scope: tuple[str, ...], digest: str
) -> tuple[SyntheticPacketApprovalReceipt, bytes]:
    approval = SyntheticPacketApprovalReceipt.model_validate_json(
        run_cli(
            "caretrace_api.synthetic_checklist",
            *scope,
            "approve-packet",
            "--content-sha256",
            digest,
            "--reviewer-id",
            str(uuid4()),
            "--reason",
            "Reviewed the bundled synthetic packet for the download smoke check.",
        )
    )
    with unchanged_database(database, "CLI Markdown export"):
        markdown = run_cli("caretrace_api.synthetic_checklist", *scope, "export-packet")
    audit_reference = f"Approval audit event: {approval.audit_event.id} (sequence {approval.audit_event.sequence})"
    if audit_reference.encode() not in markdown:
        raise RuntimeError("CLI export is missing the recorded approval audit event")
    return approval, markdown


@contextmanager
def edit_audit(
    database: Path, operation: Literal["delete", "update"]
) -> Iterator[sqlite3.Connection]:
    name = f"audit_events_no_{operation}"
    with closing(sqlite3.connect(database, autocommit=False)) as connection, connection:
        guard = connection.execute(
            "SELECT sql FROM sqlite_schema WHERE name = ? AND type = 'trigger'", (name,)
        ).fetchone()
        if guard is None:
            raise RuntimeError(f"The disposable demo is missing {name}")
        connection.execute(f"DROP TRIGGER {name}")
        yield connection
        connection.execute(guard[0])


def remove_approval_event(
    database: Path, approval: SyntheticPacketApprovalReceipt
) -> None:
    event = approval.audit_event
    with edit_audit(database, "delete") as connection:
        deleted = connection.execute(
            "DELETE FROM audit_events WHERE tenant_id = ? AND id = ? AND action = 'export_approved'",
            (event.tenant_id.hex, event.id.hex),
        )
        if deleted.rowcount != 1:
            raise RuntimeError(
                "Expected to remove exactly the recorded approval audit event"
            )


@contextmanager
def edit_approval_event(
    database: Path, approval: SyntheticPacketApprovalReceipt
) -> Iterator[sqlite3.Connection]:
    event = approval.audit_event
    with edit_audit(database, "update") as connection:
        yield connection
        saved = connection.execute(
            """SELECT payload FROM export_approvals
               WHERE tenant_id = ? AND packet_id = ? AND approval_id = ? AND packet_sha256 = ?""",
            (
                event.tenant_id.hex,
                approval.packet.content.id.hex,
                approval.packet.approval.id.hex,
                approval.packet.approval.packet_sha256,
            ),
        ).fetchone()
        if saved is None or json.loads(saved[0]) != approval.packet.model_dump(
            mode="json"
        ):
            raise RuntimeError("The audit edit must preserve the saved approval")


def change_audit_reviewer(
    database: Path, approval: SyntheticPacketApprovalReceipt
) -> None:
    event = approval.audit_event
    with edit_approval_event(database, approval) as connection:
        updated = connection.execute(
            """UPDATE audit_events SET actor_id = ?
               WHERE tenant_id = ? AND id = ? AND action = 'export_approved'
                 AND subject_id = ? AND actor_id = ?""",
            (
                uuid4().hex,
                event.tenant_id.hex,
                event.id.hex,
                approval.packet.content.id.hex,
                approval.packet.approval.review.reviewer_id.hex,
            ),
        )
        if updated.rowcount != 1:
            raise RuntimeError("Expected exactly one matching approval reviewer")


def shift_audit_timestamp(
    database: Path, approval: SyntheticPacketApprovalReceipt
) -> None:
    event = approval.audit_event
    review = approval.packet.approval.review
    original = review.reviewed_at.astimezone(UTC).replace(tzinfo=None)
    shifted = original + timedelta(seconds=1)
    with edit_approval_event(database, approval) as connection:
        updated = connection.execute(
            """UPDATE audit_events SET occurred_at = ?
               WHERE tenant_id = ? AND id = ? AND action = 'export_approved'
                 AND subject_id = ? AND actor_id = ? AND occurred_at = ?""",
            (
                shifted.isoformat(" ", timespec="microseconds"),
                event.tenant_id.hex,
                event.id.hex,
                approval.packet.content.id.hex,
                review.reviewer_id.hex,
                original.isoformat(" ", timespec="microseconds"),
            ),
        )
        if updated.rowcount != 1:
            raise RuntimeError("Expected exactly one matching approval timestamp")


def run_smoke(
    database: Path,
    case: Literal[
        "stale-evidence",
        "missing-approval-audit",
        "conflicting-audit-reviewer",
        "conflicting-audit-timestamp",
    ],
) -> None:
    receipt = SyntheticDemoReceipt.model_validate_json(
        run_cli("caretrace_api.synthetic_demo", "--database", str(database))
    )
    scope = (
        "--database",
        str(database),
        "--tenant-id",
        str(receipt.tenant_id),
        "--assessment-id",
        str(receipt.original_assessment_id),
    )
    with unchanged_database(database, "CLI draft readback"):
        draft = json.loads(
            run_cli("caretrace_api.synthetic_checklist", *scope, "draft-packet")
        )
    if (
        draft["status"] != "provisional"
        or draft["content_sha256"] != receipt.content_sha256
    ):
        raise RuntimeError("CLI draft does not match the provisional demo receipt")

    api_command = [
        sys.executable,
        "-m",
        "uvicorn",
        "caretrace_api.main:create_app",
        "--factory",
        "--host",
        "127.0.0.1",
        "--no-access-log",
    ]
    api_environment = {
        "CARETRACE_ENVIRONMENT": "development",
        "CARETRACE_ALLOWED_HOSTS": '["127.0.0.1"]',
        "CARETRACE_DATABASE_URL": "sqlite+pysqlite://",
        "CARETRACE_SYNTHETIC_PACKET_DATABASE": str(database),
    }
    query = (
        f"tenant_id={receipt.tenant_id}&assessment_id={receipt.original_assessment_id}"
    )
    with (
        httpx.Client(trust_env=False) as client,
        loopback_server(api_command, api_environment) as (origin, api),
    ):
        packet_url = f"{origin}/api/v1/synthetic/ipac/packet?{query}"
        with unchanged_database(database, "FastAPI packet preview"):
            response = first_response(client, packet_url, api)
            response.raise_for_status()
            if response.json()["content_sha256"] != receipt.content_sha256:
                raise RuntimeError("FastAPI preview does not match the demo receipt")

        web_command = [
            "node",
            "apps/web/node_modules/next/dist/bin/next",
            "dev",
            "apps/web",
            "--hostname",
            "127.0.0.1",
        ]
        web_environment = {
            "NODE_ENV": "development",
            "NEXT_TELEMETRY_DISABLED": "1",
            "CARETRACE_API_ORIGIN": origin,
            "CARETRACE_ENABLE_SYNTHETIC_PACKET_PREVIEW": "true",
        }
        with loopback_server(web_command, web_environment) as (web_origin, web):
            page_url = f"{web_origin}/synthetic-packet?{query}"
            download_path = f"/synthetic-packet/markdown?{query}"
            download_url = f"{web_origin}{download_path}"
            link = f'href="{escape(download_path, quote=True)}"'
            with unchanged_database(database, "preapproval web reads"):
                page = first_response(client, page_url, web)
                page.raise_for_status()
                if receipt.content_sha256 not in page.text or link in page.text:
                    raise RuntimeError(
                        "Expected a provisional preview without a download link"
                    )
                require_refusal(client.get(download_url), "before approval")

            approval, markdown = approve_and_export(
                database, scope, receipt.content_sha256
            )
            with unchanged_database(database, "approved web reads"):
                page = client.get(page_url)
                page.raise_for_status()
                if receipt.content_sha256 not in page.text or link not in page.text:
                    raise RuntimeError(
                        "Next.js preview is missing the approved digest or download link"
                    )
                download = client.get(download_url)
                download.raise_for_status()
                attachment_headers = {
                    "content-type": "text/markdown; charset=utf-8",
                    "content-disposition": 'attachment; filename="approved-packet.md"',
                    "cache-control": "no-store",
                }
                for name, value in attachment_headers.items():
                    if download.headers.get(name) != value:
                        raise RuntimeError(f"Unexpected download {name} header")
                if download.status_code != 200 or download.content != markdown:
                    raise RuntimeError("Next.js attachment differs from the CLI export")

            if case != "stale-evidence":
                if case == "missing-approval-audit":
                    remove_approval_event(database, approval)
                elif case == "conflicting-audit-reviewer":
                    change_audit_reviewer(database, approval)
                else:
                    shift_audit_timestamp(database, approval)
                with unchanged_database(database, case):
                    current = client.get(packet_url)
                    current.raise_for_status()
                    if current.json()["content_sha256"] != receipt.content_sha256:
                        raise RuntimeError(f"The packet digest changed during {case}")
                    page = client.get(page_url)
                    page.raise_for_status()
                    if (
                        receipt.content_sha256 not in page.text
                        or "No verified approval matches this packet." not in page.text
                        or link in page.text
                        or "Download approved Markdown" in page.text
                    ):
                        raise RuntimeError(
                            "Expected the provisional preview without a download link "
                            f"for {case}"
                        )
                    require_refusal(client.get(download_url), f"for {case}")
                return

            with closing(sqlite3.connect(database)) as connection, connection:
                update = connection.execute(
                    "UPDATE checklist_items SET payload = json_set(payload, '$.description', ?)",
                    (
                        "Revised synthetic evidence request for the download smoke check.",
                    ),
                )
                if update.rowcount != 1:
                    raise RuntimeError(
                        "Expected one saved checklist item in the disposable demo"
                    )
            with unchanged_database(database, "stale approval download"):
                changed = client.get(packet_url)
                changed.raise_for_status()
                if changed.json()["content_sha256"] == receipt.content_sha256:
                    raise RuntimeError(
                        "The edited checklist did not produce a new packet digest"
                    )
                require_refusal(
                    client.get(download_url), "after the saved evidence changed"
                )


if __name__ == "__main__":
    for case in (
        "stale-evidence",
        "missing-approval-audit",
        "conflicting-audit-reviewer",
        "conflicting-audit-timestamp",
    ):
        with TemporaryDirectory(prefix="caretrace-packet-smoke-") as directory:
            run_smoke(Path(directory) / "demo.sqlite", case)
        print(
            f"{case} smoke check passed. Stopped both services and removed the demo database.",
            flush=True,
        )
