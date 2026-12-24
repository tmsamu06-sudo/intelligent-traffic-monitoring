"""Public Traffic Monitor payloads. Paths and decoded images stay server-side."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Ratio = Annotated[float, Field(ge=0, le=1)]
Count = Annotated[int, Field(ge=0, strict=True)]
Index = Annotated[int, Field(gt=0, strict=True)]
ClassId = Literal[0, 1, 2, 3]
CLASSES = ("car", "bus", "van", "others")


class Payload(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")


class StartRequest(Payload):
    source_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9_-]+$")


class VideoItem(StartRequest):
    thumbnail_url: str
    fps: float = Field(gt=0)
    total_frames: Index
    available: bool
    reason: str | None = None

    @model_validator(mode="after")
    def check_reason(self):
        if self.available == bool(self.reason):
            raise ValueError("Only unavailable videos require a reason")
        return self


class RunInfo(StartRequest):
    model_id: str | None = None
    run_id: str
    width: Index
    height: Index
    fps: float = Field(gt=0)
    total_frames: Index
    model_name: str
    tracker_name: str
    mode: Literal["live", "replay"]
    evaluation_ious: list[Ratio] = Field(default_factory=list)


class Observation(Payload):
    track_id: Index | None = None
    class_id: ClassId
    class_name: str
    confidence: Ratio
    bbox_xyxy: tuple[float, float, float, float]

    @model_validator(mode="after")
    def check_box(self):
        x, y, right, bottom = self.bbox_xyxy
        if x >= right or y >= bottom or self.class_name != CLASSES[self.class_id]:
            raise ValueError("Invalid observation")
        return self


class FrameEvent(StartRequest):
    type: Literal["frame"] = "frame"
    run_id: str
    frame_index: Index
    source_frame_index: Count | None
    timestamp_s: float = Field(ge=0)
    image_url: str
    tracked_count: Count
    observations: list[Observation]

    @model_validator(mode="after")
    def check_tracks(self):
        ids = [o.track_id for o in self.observations if o.track_id is not None]
        if len(ids) != self.tracked_count or len(ids) != len(set(ids)):
            raise ValueError("Inconsistent or duplicate track IDs")
        return self


class EndEvent(Payload):
    type: Literal["end"] = "end"
    run_id: str
    status: Literal["completed", "stopped", "failed"]
    partial: bool
    error: str | None

    @model_validator(mode="after")
    def check_status(self):
        if self.partial != (self.status != "completed") or (self.error is not None) != (
            self.status == "failed"
        ):
            raise ValueError("Inconsistent terminal event")
        return self


class Summary(Payload):
    distinct_track_ids: Count
    max_simultaneous_tracks: Count
    tracked_observations: Count
    average_processing_ms: float | None = Field(ge=0)


class Metrics(Payload):
    tp: Count
    fp: Count
    fn: Count
    precision: Ratio | None
    recall: Ratio | None
    f1: Ratio | None
    mean_iou: Ratio | None


class ClassMetrics(Metrics):
    class_id: ClassId


class SeriesPoint(Payload):
    frame_index: Index
    timestamp_s: float = Field(ge=0)
    tracked_count: Count
    gt_count: Count | None


class EvaluationResponse(StartRequest):
    run_id: str
    iou: Ratio
    state: Literal["pending", "ready", "unavailable"]
    reason: str | None
    summary: Summary | None
    overall: Metrics | None
    by_class: list[ClassMetrics]
    series: list[SeriesPoint]
