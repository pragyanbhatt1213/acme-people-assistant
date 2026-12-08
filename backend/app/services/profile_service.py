from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.core.errors import DataIntegrityError
from app.repositories import employees
from app.schemas.widgets import ProfileData

if TYPE_CHECKING:
    from app.api.deps import Principal


def get_my_profile(db: Session, principal: Principal) -> ProfileData:
    row = employees.get_profile(db, principal.employee_id)
    if row is None:
        raise DataIntegrityError()
    return ProfileData(
        employee_code=row.employee_code,
        name=row.name,
        department=row.department,
        designation=row.designation,
        manager_name=row.manager_name,
        join_date=row.join_date,
        location=row.location,
    )
