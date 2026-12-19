"""GET /features — the roadmap traceability matrix (E153, issue #78).

Reads `apex.feature_matrix` from process memory only: like `/registry`, it
has no external dependency, so its status is always `real`. The statuses it
carries are reviewed declarations with linked evidence, not measurements.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from apex import feature_matrix
from apex.api.schemas import DataEnvelope

router = APIRouter(prefix="/features", tags=["features"])


class FeatureOut(BaseModel):
    id: str
    title: str
    priority: Literal["P0", "P1", "P2"]
    domain: str
    status: Literal["in_menu", "read_only", "offline", "planned"]
    menu_route: str | None
    backend: list[str]
    evidence: list[str]
    missing: str
    owner_validated: bool
    first_batch: bool


class FeatureMatrixOut(BaseModel):
    schema_id: str
    total: int
    first_batch_total: int
    by_status: dict[str, int]
    owner_validated: int
    domains: list[str]
    features: list[FeatureOut]


@router.get("", response_model=DataEnvelope[FeatureMatrixOut])
def get_features() -> DataEnvelope[FeatureMatrixOut]:
    data = feature_matrix.summary()
    return DataEnvelope(
        status="real",
        data=FeatureMatrixOut(
            schema_id=str(data["schema"]),
            total=int(data["total"]),  # type: ignore[arg-type]
            first_batch_total=int(data["first_batch_total"]),  # type: ignore[arg-type]
            by_status=data["by_status"],  # type: ignore[arg-type]
            owner_validated=int(data["owner_validated"]),  # type: ignore[arg-type]
            domains=list(feature_matrix.DOMAINS),
            features=[FeatureOut(**row) for row in data["features"]],  # type: ignore[union-attr]
        ),
    )
