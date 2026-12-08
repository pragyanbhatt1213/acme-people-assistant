import pytest

from app.core.rate_limiter import SlidingWindowRateLimiter
from tests.fakes import FakeLLMClient


@pytest.fixture
def chat_harness(api_client):
    fake = FakeLLMClient({})
    api_client.app.state.chat_orchestrator._llm_client = fake
    api_client.app.state.chat_limiter = SlidingWindowRateLimiter(limit=100)
    return api_client, fake
