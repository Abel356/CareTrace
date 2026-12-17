from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError

from caretrace_api.database import Database
from caretrace_api.errors import ErrorEnvelope
from caretrace_api.synthetic_checklist import (
    SyntheticPacketApprovalReceipt,
    SyntheticPacketDraft,
    export_synthetic_packet_markdown,
    read_synthetic_packet_approval,
    read_synthetic_packet_draft,
)
from caretrace_api.synthetic_review import open_review_database

MARKDOWN_MEDIA_TYPE = "text/markdown"


class PacketQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: UUID
    assessment_id: UUID


def _require_unique_query_parameters(request: Request) -> None:
    if len(request.query_params.multi_items()) != len(PacketQuery.model_fields):
        raise RequestValidationError(
            [{"loc": ("query",), "msg": "Query parameters must appear once"}]
        )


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
    router = APIRouter(
        responses={status: {"model": ErrorEnvelope} for status in (404, 422, 503)}
    )

    @router.get(
        "/synthetic/ipac/packet",
        summary="Preview a prepared synthetic IPAC packet",
    )
    def preview_synthetic_packet(
        request: Request, query: Annotated[PacketQuery, Query()]
    ) -> SyntheticPacketDraft:
        _require_unique_query_parameters(request)
        with _open_packet_database(path) as database:
            return read_synthetic_packet_draft(
                database, query.tenant_id, query.assessment_id
            )

    @router.get(
        "/synthetic/ipac/packet/approval",
        summary="Read a recorded synthetic IPAC packet approval",
    )
    def get_synthetic_packet_approval(
        request: Request, query: Annotated[PacketQuery, Query()]
    ) -> SyntheticPacketApprovalReceipt:
        _require_unique_query_parameters(request)
        with _open_packet_database(path) as database:
            return read_synthetic_packet_approval(
                database, query.tenant_id, query.assessment_id
            )

    @router.get(
        "/synthetic/ipac/packet/markdown",
        summary="Download the approved synthetic IPAC packet",
        response_class=Response,
        responses={
            200: {"content": {MARKDOWN_MEDIA_TYPE: {"schema": {"type": "string"}}}}
        },
    )
    def download_synthetic_packet(
        request: Request, query: Annotated[PacketQuery, Query()]
    ) -> Response:
        _require_unique_query_parameters(request)
        with _open_packet_database(path) as database:
            markdown = export_synthetic_packet_markdown(
                database, query.tenant_id, query.assessment_id
            )
        return Response(
            markdown,
            media_type=MARKDOWN_MEDIA_TYPE,
            headers={
                "Content-Disposition": 'attachment; filename="approved-packet.md"'
            },
        )

    return router
