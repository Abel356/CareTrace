"""Exercise the synthetic packet download from the repository root."""

import json
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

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


def run_smoke(database: Path) -> None:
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

    run_cli(
        "caretrace_api.synthetic_checklist",
        *scope,
        "approve-packet",
        "--content-sha256",
        receipt.content_sha256,
        "--reviewer-id",
        str(uuid4()),
        "--reason",
        "Reviewed the bundled synthetic packet for the download smoke check.",
    )
    with unchanged_database(database, "CLI Markdown export"):
        markdown = run_cli("caretrace_api.synthetic_checklist", *scope, "export-packet")
    if not markdown:
        raise RuntimeError("CLI export returned an empty attachment")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="caretrace-packet-smoke-") as directory:
        run_smoke(Path(directory) / "demo.sqlite")
