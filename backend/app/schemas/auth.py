from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LoginOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    employee_code: str
    name: str


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    employee_code: str = Field(pattern=r"^\d{4}$")


class EmployeeSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    employee_code: str
    name: str
    first_name: str


class LoginResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_at: datetime
    employee: EmployeeSummary


class MeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    employee: EmployeeSummary
