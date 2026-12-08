import pytest
from pydantic import ValidationError

from app.schemas.widgets import PolicyData

_SECTION = {
    "section_id": "CASUAL_QUOTA",
    "title": "Casual leave entitlement",
    "content": "Each full-time employee receives 8 days of Casual leave.",
    "version": "1.0",
    "effective_from": "2026-01-01",
}


@pytest.mark.parametrize("sections", [[], [_SECTION, _SECTION]])
def test_policy_data_rejects_zero_or_two_sections(sections: list[dict[str, str]]) -> None:
    with pytest.raises(ValidationError):
        PolicyData(sections=sections)
