from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy.engine import Engine
from starlette.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp

from app.api import auth, chat, employees, leaves
from app.core.config import Settings, get_settings
from app.core.errors import exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import BodySizeLimitMiddleware, SecurityHeadersMiddleware
from app.core.rate_limiter import SlidingWindowRateLimiter
from app.core.request_context import RequestContextMiddleware
from app.db.engine import get_engine
from app.llm.client import LLMClient, LLMUnavailable, ModelPreference, PolicyRef
from app.llm.gemini_client import GeminiClient
from app.schemas.llm import ToolCall
from app.services.chat_orchestrator import ChatOrchestrator
from app.services.history_store import HistoryStore
from app.services.name_index_service import get_name_index


class _RequestContextFastAPI(FastAPI):
    def build_middleware_stack(self) -> ASGIApp:
        return RequestContextMiddleware(super().build_middleware_stack())


class _UnavailableLLMClient:
    def decide(
        self,
        *,
        user_messages: list[str],
        policy_refs: list[PolicyRef],
        model_preference: ModelPreference = "primary",
    ) -> ToolCall:
        raise LLMUnavailable()


def create_app(
    settings: Settings | None = None,
    *,
    engine: Engine | None = None,
    login_limiter: SlidingWindowRateLimiter | None = None,
    chat_limiter: SlidingWindowRateLimiter | None = None,
    llm_client: LLMClient | None = None,
) -> FastAPI:
    configured = settings or get_settings()
    configure_logging(configured.log_level)
    if llm_client is None:
        api_key = configured.gemini_api_key
        if api_key is None or api_key == SecretStr("replace-me"):
            llm_client = _UnavailableLLMClient()
        else:
            llm_client = GeminiClient(configured)
    application = _RequestContextFastAPI(
        title="Acme People API",
        docs_url="/docs" if configured.app_env == "dev" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if configured.app_env == "dev" else None,
        exception_handlers=exception_handlers(),
    )
    application.state.settings = configured
    application.state.engine = engine if engine is not None else get_engine(configured)
    application.state.login_limiter = (
        login_limiter
        if login_limiter is not None
        else SlidingWindowRateLimiter(configured.login_rate_limit_per_min)
    )
    application.state.chat_limiter = (
        chat_limiter
        if chat_limiter is not None
        else SlidingWindowRateLimiter(configured.chat_rate_limit_per_min)
    )
    application.state.history_store = HistoryStore(configured.history_max_messages)
    application.state.chat_orchestrator = ChatOrchestrator(
        llm_client,
        get_name_index,
        configured,
        history_store=application.state.history_store,
    )

    application.include_router(auth.router)
    application.include_router(employees.router)
    application.include_router(leaves.router)
    application.include_router(chat.router)

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(BodySizeLimitMiddleware, max_bytes=configured.max_request_bytes)
    if configured.app_env == "dev":
        application.add_middleware(
            CORSMiddleware,
            allow_origins=[configured.frontend_origin],
            allow_credentials=False,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
        )
    application.middleware_stack = application.build_middleware_stack()
    return application


app = create_app()
