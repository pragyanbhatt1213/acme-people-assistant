from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.widgets import Widget

Status = Literal["success", "not_found", "refusal", "out_of_scope", "clarify", "error"]


class Envelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    status: Status
    code: str | None = None
    message: str
    widget: Widget | None = None
    retryable: bool = False
    retry_after_seconds: int | None = None
