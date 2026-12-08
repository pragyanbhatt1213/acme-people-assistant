from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProfileData(StrictModel):
    employee_code: str
    name: str
    department: str
    designation: str
    manager_name: str | None
    join_date: date
    location: str


class BalanceItem(StrictModel):
    leave_type: str
    allocated: int = Field(ge=0)
    used: int = Field(ge=0)
    remaining: int = Field(ge=0)
    pending: int = Field(ge=0)


class BalanceTotals(StrictModel):
    allocated: int = Field(ge=0)
    used: int = Field(ge=0)
    remaining: int = Field(ge=0)


class BalanceData(StrictModel):
    year: int
    items: list[BalanceItem]
    totals: BalanceTotals | None
    totals_complete: bool
    unavailable_types: list[str]


class HistoryItem(StrictModel):
    leave_type: str
    start_date: date
    end_date: date
    days: int = Field(ge=1)
    status: Literal["approved", "pending", "rejected"]


class HistoryData(StrictModel):
    items: list[HistoryItem]
    limit: int = Field(ge=1)


class PolicySectionItem(StrictModel):
    section_id: str
    title: str
    content: str
    version: str
    effective_from: date


class PolicyData(StrictModel):
    sections: list[PolicySectionItem] = Field(min_length=1, max_length=1)


class ProfileWidget(StrictModel):
    type: Literal["employee_profile"]
    data: ProfileData


class BalanceWidget(StrictModel):
    type: Literal["leave_balance"]
    data: BalanceData


class HistoryWidget(StrictModel):
    type: Literal["leave_history"]
    data: HistoryData


class PolicyWidget(StrictModel):
    type: Literal["policy_reference"]
    data: PolicyData


Widget = Annotated[
    ProfileWidget | BalanceWidget | HistoryWidget | PolicyWidget,
    Field(discriminator="type"),
]
