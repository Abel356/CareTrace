import argparse
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from alembic.util import CommandError
from caretrace_contracts.assessment import CoverageLabel, ReviewRecord
from caretrace_contracts.common import Contract, Sha256
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from caretrace_api.database import Database
from caretrace_api.synthetic_checklist import (
    SYNTHETIC_EVIDENCE_REFERENCE,
    assign_synthetic_checklist_item,
    draft_synthetic_checklist_item,
    draft_synthetic_packet,
    review_synthetic_checklist_item,
    submit_synthetic_checklist_item,
)
from caretrace_api.synthetic_coverage import PolicyExample, load_policy_example
from caretrace_api.synthetic_review import (
    open_review_database,
    record_synthetic_override,
)


class SyntheticDemoReceipt(Contract):
    tenant_id: UUID
    original_assessment_id: UUID
    content_sha256: Sha256


def prepare_synthetic_packet(database: Database) -> SyntheticDemoReceipt:
    tenant_id = load_policy_example(PolicyExample.AMBIGUOUS).document.tenant_id
    owner_id, reviewer_id = uuid4(), uuid4()
    original_id = record_synthetic_override(
        database,
        ReviewRecord(
            reviewer_id=reviewer_id,
            reviewed_at=datetime.now(UTC),
            reason="The bundled policy wording does not document implementation.",
        ),
        CoverageLabel.NO_SUPPORT,
    )
    scope = (database, tenant_id, original_id)
    draft_synthetic_checklist_item(*scope)
    assign_synthetic_checklist_item(*scope, owner_id=owner_id, actor_id=reviewer_id)
    submit_synthetic_checklist_item(
        *scope, actor_id=owner_id, evidence_reference=SYNTHETIC_EVIDENCE_REFERENCE
    )
    review_synthetic_checklist_item(
        *scope,
        ReviewRecord(
            reviewer_id=reviewer_id,
            reviewed_at=datetime.now(UTC),
            reason="Reviewed the bundled fictional surveillance protocol.",
        ),
    )
    return SyntheticDemoReceipt(
        tenant_id=tenant_id,
        original_assessment_id=original_id,
        content_sha256=draft_synthetic_packet(*scope).content_sha256(),
    )


def create_synthetic_demo(path: Path) -> SyntheticDemoReceipt:
    migration_file = Path("infra/alembic.ini").resolve()
    if not migration_file.is_file():
        raise ValueError("run synthetic demo setup from the CareTrace repository root")
    path = path.expanduser().absolute()
    try:
        path.open("xb").close()
    except FileExistsError as error:
        raise ValueError("select a new SQLite path; the path already exists") from error

    try:
        database = open_review_database(path, read_only=False)
        try:
            migrations = Config(migration_file)
            with database.engine.begin() as connection:
                migrations.attributes["connection"] = connection
                command.upgrade(migrations, "head")
            return prepare_synthetic_packet(database)
        finally:
            database.dispose()
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Prepare a provisional synthetic packet in a fresh SQLite file"
    )
    parser.add_argument(
        "--database", type=Path, required=True, help="new local SQLite file"
    )
    args = parser.parse_args()

    try:
        receipt = create_synthetic_demo(args.database)
    except (OSError, SQLAlchemyError, CommandError):
        parser.error("could not initialize the synthetic demo SQLite file")
    except ValidationError as error:
        parser.error(error.errors(include_input=False)[0]["msg"])
    except ValueError as error:
        parser.error(str(error))
    print(receipt.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
