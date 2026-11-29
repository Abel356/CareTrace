import re
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, field_validator

from caretrace_api.errors import ErrorEnvelope
from caretrace_api.synthetic_coverage import (
    CoverageComparison,
    PolicyExample,
    compare_policy_example,
)

router = APIRouter()


class CoverageQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    as_of: date
    example: PolicyExample

    @field_validator("as_of", mode="before")
    @classmethod
    def validate_date_format(cls, value: object) -> str:
        if not isinstance(value, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value
        ):
            raise ValueError("as_of must be a calendar date in YYYY-MM-DD format")
        return value


@router.get(
    "/synthetic/ipac/coverage",
    responses={422: {"model": ErrorEnvelope}},
    summary="Compare a bundled synthetic policy with verified IPAC evidence",
)
def synthetic_ipac_coverage(
    request: Request, query: Annotated[CoverageQuery, Query()]
) -> CoverageComparison:
    if len(request.query_params.multi_items()) != len(CoverageQuery.model_fields):
        raise RequestValidationError(
            [{"loc": ("query",), "msg": "Query parameters must appear once"}]
        )
    return compare_policy_example(query.example, query.as_of)
