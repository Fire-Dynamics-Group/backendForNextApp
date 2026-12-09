from pydantic import BaseModel, model_validator
from typing import List, Optional


class UnprotectedRegion(BaseModel):
    """One unprotected rectangle on an elevation, in metres.

    The origin is the left-hand base of the elevation. ``start`` and ``end``
    run along the facade; ``base`` and ``top`` run upward. upload-canvas also
    sends ``width`` and ``height`` on each piece (end − start and top − base).
    Those echoes are accepted and are not used: the rectangle is start/end/base/top.
    """

    start: float
    end: float
    base: float
    top: float
    width: Optional[float] = None
    height: Optional[float] = None

    @model_validator(mode="after")
    def _positive_span(self):
        if not self.end > self.start:
            raise ValueError("end must be greater than start")
        if not self.top > self.base:
            raise ValueError("top must be greater than base")
        return self


class Elevation(BaseModel):
    boundary_distance: float
    height: float
    width: float
    has_suppression: bool = False
    # Omitted or empty: width × height is the unprotected enclosing rectangle.
    regions: Optional[List[UnprotectedRegion]] = None


class EfsRequest(BaseModel):
    elevations: List[Elevation]
    is_commercial: bool = True


class ElevationResult(BaseModel):
    elevation_number: int
    boundary_distance: str
    er_height: str
    er_width: str
    bre_height: str
    bre_width: str
    bre_percentage: str
    allowable_area: str
    actual_area: str
    actual_protected_area: str
    actual_percentage: str


class EfsResponse(BaseModel):
    elevations: List[ElevationResult]


class EfsBr187ElevationIn(BaseModel):
    label: str
    narrative: str = ""
    assumption: str = ""
    has_protection: bool = False
    image_b64: Optional[str] = None


class EfsBr187ReportRequest(BaseModel):
    project_name: str = "External Fire Spread Assessment"
    fire_resistance: str = "60/15 minutes"
    overview_text: str = ""
    overview_image_b64: Optional[str] = None
    elevations: List[EfsBr187ElevationIn] = []
    figure_start: int = 1
