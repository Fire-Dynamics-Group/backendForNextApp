from pydantic import BaseModel
from typing import List, Optional


class Elevation(BaseModel):
    boundary_distance: float
    height: float
    width: float
    has_suppression: bool = False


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
