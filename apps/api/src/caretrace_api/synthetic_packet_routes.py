from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError

from caretrace_api.database import Database
from caretrace_api.errors import ErrorEnvelope
from caretrace_api.synthetic_checklist import (
    SyntheticPacketDraft,
    read_synthetic_packet_draft,
)
from caretrace_api.synthetic_review import open_review_database


class PacketQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: UUID
    assessment_id: UUID


@contextmanager
def _open_packet_database(path: Path) -> Iterator[Database]:
    try:
        database = open_review_database(path, read_only=True)
    except (OSError, ValueError, SQLAlchemyError):
        raise HTTPException(status_code=503) from None
    try:
        yield database
    except ValueError:
        raise HTTPException(status_code=404) from None
    except (OSError, SQLAlchemyError):
        raise HTTPException(status_code=503) from None
    finally:
        database.dispose()


def create_packet_router(path: Path) -> APIRouter:
    router = APIRouter()

    @router.get(
        "/synthetic/ipac/packet",
        responses={status: {"model": ErrorEnvelope} for status in (404, 422, 503)},
        summary="Preview a prepared synthetic IPAC packet",
    )
    def preview_synthetic_packet(
        request: Request, query: Annotated[PacketQuery, Query()]
    ) -> SyntheticPacketDraft:
        if len(request.query_params.multi_items()) != len(PacketQuery.model_fields):
            raise RequestValidationError(
                [{"loc": ("query",), "msg": "Query parameters must appear once"}]
            )
        with _open_packet_database(path) as database:
            return read_synthetic_packet_draft(
                database, query.tenant_id, query.assessment_id
            )

    return router
