from sqlalchemy.orm import Session
from starlette.requests import Request

from app.api.deps import get_current_principal
from app.guardrails.prefilter import prefilter
from app.services.name_index_service import NameIndexCache


def test_SEC_01_02_name_index_uses_all_real_employee_rows(db_session: Session, api_client) -> None:
    login = api_client.post("/api/v1/auth/login", json={"employee_code": "1001"})
    assert login.status_code == 200
    token = login.json()["token"]
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/chat",
        "headers": [(b"authorization", f"Bearer {token}".encode("ascii"))],
        "query_string": b"",
        "app": api_client.app,
    }
    principal = get_current_principal(Request(scope), db_session)
    assert principal.employee_code == "1001"

    index = NameIndexCache().get(db_session)

    third_party = (
        "show employee 1002",
        "email priya.sharma@acme.example her balance",
    )
    for message in third_party:
        result = prefilter(message, principal, index)
        assert result.decision == "REFUSE_THIRD_PARTY", message

    for message in (
        "Show my balance",
        "my code is 1001, show my balance",
        "alex.morgan@acme.example, show my balance",
    ):
        result = prefilter(message, principal, index)
        assert result.decision == "PASS", message
