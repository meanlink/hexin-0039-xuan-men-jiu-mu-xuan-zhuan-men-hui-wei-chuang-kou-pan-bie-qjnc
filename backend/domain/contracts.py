from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

Code = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9-]{3,22}$")]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
Travel = Literal["short", "wide"]
Direction = Literal["cw", "ccw"]
Elapsed = Annotated[int, Field(ge=0, le=12000)]
Angle = Annotated[float, Field(ge=-100, le=100, allow_inf_nan=False)]


class DoorSpec(BaseModel):
    code: Code
    label: Label
    travel_family: Travel
    resting_band_deg: Annotated[float, Field(ge=0.3, le=3.0, allow_inf_nan=False)]


class Curve(BaseModel):
    elapsed_ms: Annotated[list[Elapsed], Field(min_length=7, max_length=7)]
    angle_deg: Annotated[list[Angle], Field(min_length=7, max_length=7)]

    @model_validator(mode="after")
    def increasing_clock(self):
        if self.elapsed_ms[0] != 0 or any(
            following - current < 50 for current, following in zip(self.elapsed_ms, self.elapsed_ms[1:])
        ):
            raise ValueError("Release starts at zero with at least 50 ms between rows")
        return self


class TraceEntry(Curve):
    direction: Direction


class ReferenceEntry(Curve):
    code: Code
    travel_family: Travel
    observed_class: Literal["normal", "drag", "bounce"]


class MarkEntry(BaseModel):
    tag: Code
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=200)]


GridWidth = Annotated[float, Field(gt=0.0, le=5.0, allow_inf_nan=False)]


class AssessRequest(BaseModel):
    grid_width_deg: GridWidth


class CorrectionEntry(Curve):
    direction: Direction
    grid_width_deg: GridWidth
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=200)]
