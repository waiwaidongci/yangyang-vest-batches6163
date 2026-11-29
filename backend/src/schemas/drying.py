from pydantic import BaseModel, ConfigDict, Field, constr
from typing import Annotated


class DryingActualImport(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: Annotated[str, constr(strip_whitespace=True, min_length=2, max_length=140)]
    csv: str = Field(min_length=5, max_length=600_000)


class DryingActualInfo(BaseModel):
    id: int
    name: str
    checksum: str
    count: int
    skipped: int


class DryingModelCreate(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    actuals_id: int = Field(gt=0)
    label: str = Field(min_length=2, max_length=140)


class DryingModelInfo(BaseModel):
    id: int
    label: str
    version: str
    status: str
    actuals_id: int
    passes_error_gate: bool
    created_at: str
    decided_at: str | None
