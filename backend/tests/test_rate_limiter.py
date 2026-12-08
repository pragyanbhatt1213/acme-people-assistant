from threading import Thread

from app.core.rate_limiter import SlidingWindowRateLimiter


def test_RATE_02_sliding_window_uses_injectable_clock() -> None:
    now = [100.0]
    limiter = SlidingWindowRateLimiter(limit=2, window_seconds=10, clock=lambda: now[0])

    assert limiter.consume("client") is None
    assert limiter.consume("client") is None
    assert limiter.consume("client") == 10
    now[0] = 110.0
    assert limiter.consume("client") is None


def test_RATE_01_limiter_is_thread_safe() -> None:
    limiter = SlidingWindowRateLimiter(limit=1, clock=lambda: 100.0)
    results: list[float | None] = []

    def consume() -> None:
        results.append(limiter.consume("same-client"))

    threads = [Thread(target=consume) for _ in range(10)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results.count(None) == 1
    assert results.count(60.0) == 9
