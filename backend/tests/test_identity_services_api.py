import logging
import re
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.api.deps import get_current_principal
from app.core.rate_limiter import SlidingWindowRateLimiter
from app.core.security import generate_token, hash_token
from app.db.models import Employee, LeaveType
from app.db.models import Session as SessionModel
from app.main import create_app
from app.repositories.leaves import BalanceRow
from app.schemas import auth, chat, envelopes, widgets


def _login(client, code: str = "1001") -> tuple[str, dict]:
    response = client.post("/api/v1/auth/login", json={"employee_code": code})
    assert response.status_code == 200
    data = response.json()
    return data["token"], data


def _authorized(client, token: str, path: str):
    return client.get(path, headers={"Authorization": f"Bearer {token}"})


def _create_token_session(database_engine, employee_code: str, *, expires_at: datetime):
    token = generate_token()
    with Session(database_engine) as db, db.begin():
        employee_id = db.scalar(select(Employee.id).where(Employee.employee_code == employee_code))
        assert employee_id is not None
        session_id = SessionModel(
            employee_id=employee_id,
            token_hash=hash_token(token),
            expires_at=expires_at,
        )
        db.add(session_id)
        db.flush()
        return token, session_id.id


def test_AUTH_01_missing_bearer_returns_generic_401(api_client) -> None:
    response = api_client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"


def test_AUTH_02_malformed_bearer_returns_generic_401(api_client) -> None:
    response = api_client.get("/api/v1/auth/me", headers={"Authorization": "Basic not-a-token"})
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"


def test_AUTH_03_invalid_bearer_returns_generic_401(api_client) -> None:
    response = api_client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid"})
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"


def test_AUTH_04_expired_session_is_rejected(api_client, database_engine) -> None:
    token, _session_id = _create_token_session(
        database_engine, "1001", expires_at=datetime.now(UTC) - timedelta(seconds=1)
    )
    response = _authorized(api_client, token, "/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"


def test_AUTH_05_revoked_session_is_rejected(api_client, database_engine) -> None:
    token, session_id = _create_token_session(
        database_engine, "1001", expires_at=datetime.now(UTC) + timedelta(hours=1)
    )
    with Session(database_engine) as db, db.begin():
        session = db.get(SessionModel, session_id)
        assert session is not None
        session.revoked_at = datetime.now(UTC)
    response = _authorized(api_client, token, "/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"


def test_AUTH_06_inactive_employee_session_is_rejected(api_client, database_engine) -> None:
    token, _session_id = _create_token_session(
        database_engine, "1012", expires_at=datetime.now(UTC) + timedelta(hours=1)
    )
    response = _authorized(api_client, token, "/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"


def test_invalid_or_inactive_login_has_same_response(api_client) -> None:
    inactive = api_client.post("/api/v1/auth/login", json={"employee_code": "1012"})
    unknown = api_client.post("/api/v1/auth/login", json={"employee_code": "9999"})
    assert inactive.status_code == unknown.status_code == 401
    inactive_body = inactive.json()
    unknown_body = unknown.json()
    inactive_body.pop("request_id")
    unknown_body.pop("request_id")
    assert inactive_body == unknown_body
    assert inactive.json()["code"] == "INVALID_LOGIN"


def test_SEC_04_schemas_exclude_internal_identity_fields() -> None:
    forbidden = {"employee_id", "user_id", "manager_id", "id"}
    schema_models = [
        auth.LoginOption,
        auth.LoginRequest,
        auth.EmployeeSummary,
        auth.LoginResponse,
        auth.MeResponse,
        chat.ChatRequest,
        envelopes.Envelope,
        widgets.ProfileData,
        widgets.BalanceItem,
        widgets.BalanceTotals,
        widgets.BalanceData,
        widgets.HistoryItem,
        widgets.HistoryData,
        widgets.PolicySectionItem,
        widgets.PolicyData,
        widgets.ProfileWidget,
        widgets.BalanceWidget,
        widgets.HistoryWidget,
        widgets.PolicyWidget,
    ]
    assert all(issubclass(model, BaseModel) for model in schema_models)
    for model in schema_models:
        assert forbidden.isdisjoint(model.model_fields), model.__name__
        assert model.model_config.get("extra") == "forbid", model.__name__


def test_SEC_05_no_employee_id_routes_or_query_selection(api_client) -> None:
    missing_route = api_client.get("/api/v1/employees/1002")
    query_id = api_client.get("/api/v1/leaves/balance?employee_id=1002")
    assert missing_route.status_code == 404
    assert query_id.status_code == 422
    assert query_id.json()["code"] == "VALIDATION_ERROR"


def test_login_stores_only_hash_and_me_uses_session_principal(api_client, database_engine) -> None:
    token, result = _login(api_client)
    assert result["employee"]["employee_code"] == "1001"
    assert len(token) >= 40
    stored_hash = hash_token(token)
    with Session(database_engine) as db:
        row = db.scalar(select(SessionModel).where(SessionModel.token_hash == stored_hash))
        assert row is not None
        assert row.token_hash == stored_hash
        assert token not in row.token_hash
    me = _authorized(api_client, token, "/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["employee"]["name"] == "Alex Morgan"
    assert me.headers["cache-control"] == "no-store"


def test_SEC_profile_and_auth_responses_never_expose_email(api_client) -> None:
    token, login_result = _login(api_client)
    assert "email" not in str(login_result).casefold()

    login_options = api_client.get("/api/v1/auth/employees")
    profile = _authorized(api_client, token, "/api/v1/employees/me")
    auth_me = _authorized(api_client, token, "/api/v1/auth/me")
    assert login_options.status_code == profile.status_code == auth_me.status_code == 200
    assert "email" not in login_options.text.casefold()
    assert "email" not in profile.text.casefold()
    assert "email" not in auth_me.text.casefold()
    logout = api_client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert logout.status_code == 200
    assert "email" not in logout.text.casefold()


def test_logout_revokes_current_session(api_client) -> None:
    token, _ = _login(api_client)
    response = api_client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Signed out."
    assert _authorized(api_client, token, "/api/v1/auth/me").status_code == 401


def test_DB_03_zero_missing_and_error_balances_are_distinct(api_client) -> None:
    sara_token, _ = _login(api_client, "1004")
    zero = _authorized(api_client, sara_token, "/api/v1/leaves/balance").json()
    annual = next(
        item for item in zero["widget"]["data"]["items"] if item["leave_type"] == "Annual"
    )
    assert annual["remaining"] == 0

    arjun_token, _ = _login(api_client, "1009")
    missing = _authorized(api_client, arjun_token, "/api/v1/leaves/balance").json()
    assert missing["status"] == "success"
    assert missing["widget"]["data"]["totals_complete"] is False
    assert "Casual" in missing["widget"]["data"]["unavailable_types"]
    assert all(item["leave_type"] != "Casual" for item in missing["widget"]["data"]["items"])

    with patch(
        "app.repositories.leaves.get_balances",
        side_effect=OperationalError("SELECT", {}, RuntimeError("sensitive driver data")),
    ):
        error = _authorized(api_client, sara_token, "/api/v1/leaves/balance")
    assert error.status_code == 503
    assert error.json()["code"] == "DB_UNAVAILABLE"
    assert "sensitive driver data" not in error.text


def test_DB_04_corrupt_balance_fails_closed(api_client, database_engine) -> None:
    token, _ = _login(api_client)
    with Session(database_engine) as db:
        type_ids = {
            name: leave_type_id
            for leave_type_id, name in db.execute(select(LeaveType.id, LeaveType.name))
        }
    invalid_rows = [
        BalanceRow(type_ids["Annual"], "Annual", 2, 3, -1),
        BalanceRow(type_ids["Sick"], "Sick", 10, 0, 10),
        BalanceRow(type_ids["Casual"], "Casual", 8, 0, 8),
    ]
    with (
        patch("app.repositories.leaves.get_balances", return_value=invalid_rows),
        patch("app.repositories.leaves.get_pending_days_by_type", return_value={}),
    ):
        response = _authorized(api_client, token, "/api/v1/leaves/balance")
    assert response.status_code == 500
    assert response.json()["code"] == "DATA_INTEGRITY"
    assert response.json()["widget"] is None


def test_H_5_balance_message_numbers_match_returned_rows(api_client) -> None:
    token, _ = _login(api_client)
    response = _authorized(api_client, token, "/api/v1/leaves/balance")
    body = response.json()
    data = body["widget"]["data"]
    remaining = sum(item["remaining"] for item in data["items"])
    numbers = [int(value) for value in re.findall(r"\d+", body["message"])]
    assert data["totals"]["remaining"] == remaining
    assert numbers == [data["year"], remaining]


def test_ERR_01_02_errors_do_not_leak_driver_text(api_client) -> None:
    token, _ = _login(api_client)
    with patch(
        "app.repositories.employees.get_profile",
        side_effect=OperationalError(
            "SELECT private_sql", {}, RuntimeError("driver secret path C:\\private")
        ),
    ):
        response = _authorized(api_client, token, "/api/v1/employees/me")
    assert response.status_code == 503
    assert response.json()["code"] == "DB_UNAVAILABLE"
    for sensitive in ("private_sql", "driver secret path", "Traceback", "C:\\private"):
        assert sensitive not in response.text


def test_SEC_LOG_01_token_never_appears_in_json_logs(caplog) -> None:
    from app.core.logging import log_event

    token = "opaque-token-secret"
    log_event(
        logging.getLogger("test.security"),
        logging.WARNING,
        "login",
        token=token,
        message=token,
        employee_code="1001",
    )
    assert token not in caplog.text


def test_RATE_03_login_rate_limit_returns_retry_after(api_client) -> None:
    api_client.app.state.login_limiter = SlidingWindowRateLimiter(limit=1, clock=lambda: 10.0)
    first = api_client.post("/api/v1/auth/login", json={"employee_code": "1001"})
    second = api_client.post("/api/v1/auth/login", json={"employee_code": "1001"})
    assert first.status_code == 200
    assert second.status_code == 429
    assert second.headers["retry-after"] == "60"
    assert second.json()["code"] == "RATE_LIMITED"


def test_body_limit_security_headers_and_request_id(api_client) -> None:
    too_large = api_client.post(
        "/api/v1/auth/login",
        content=b"x" * 8193,
        headers={"Content-Type": "application/json"},
    )
    assert too_large.status_code == 413
    assert too_large.json()["code"] == "PAYLOAD_TOO_LARGE"

    token, _ = _login(api_client)
    response = api_client.get(
        "/api/v1/employees/me",
        headers={
            "Authorization": f"Bearer {token}",
            "X-Request-ID": "client-controlled",
        },
    )
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"].startswith("req_")
    assert response.headers["x-request-id"] != "client-controlled"


def test_ERR_01_dependency_exception_keeps_request_id_and_safe_500(
    api_client,
    caplog,
) -> None:
    private_error = "private dependency exception text"

    def failing_dependency():
        raise RuntimeError(private_error)

    api_client.app.dependency_overrides[get_current_principal] = failing_dependency
    try:
        response = api_client.post(
            "/api/v1/chat",
            json={"action": "profile"},
            headers={"X-Request-ID": "client-controlled"},
        )
    finally:
        api_client.app.dependency_overrides.pop(get_current_principal, None)

    body = response.json()
    request_id = body["request_id"]
    assert response.status_code == 500
    assert body["code"] == "INTERNAL_ERROR"
    assert request_id.startswith("req_")
    assert response.headers.get_list("x-request-id") == [request_id]
    assert request_id != "client-controlled"
    assert private_error not in response.text
    assert "Traceback" not in response.text
    assert private_error not in caplog.text
    assert "Traceback" not in caplog.text


def test_health_route_openapi_environment_and_dev_cors(api_client, database_engine) -> None:
    health = api_client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    prod_settings = api_client.app.state.settings.model_copy(update={"app_env": "prod"})
    prod_app = create_app(prod_settings, engine=database_engine)
    assert prod_app.openapi_url is None
    assert prod_app.docs_url is None

    denied = api_client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "https://not-allowed.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    allowed = api_client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": api_client.app.state.settings.frontend_origin,
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in denied.headers
    assert allowed.headers["access-control-allow-origin"] == (
        api_client.app.state.settings.frontend_origin
    )
