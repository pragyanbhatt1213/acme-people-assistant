from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str | None = None
    action: Literal["profile", "balance", "history"] | None = None
    model_preference: Literal["primary", "alternate"] = "primary"

    @model_validator(mode="after")
    def exactly_one_input(self) -> "ChatRequest":
        if (self.message is None) == (self.action is None):
            raise ValueError("Exactly one of message or action is required.")
        if self.action is not None and self.model_preference != "primary":
            raise ValueError("Alternate model preference is only valid for a message.")
        return self
