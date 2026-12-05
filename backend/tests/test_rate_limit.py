from app.core.rate_limit import InMemorySlidingWindowLimiter


def test_blocks_after_limit_and_recovers():
    now = [0.0]
    limiter = InMemorySlidingWindowLimiter(2, 60, clock=lambda: now[0])
    assert limiter.check("a").allowed
    assert limiter.check("a").allowed
    blocked = limiter.check("a")
    assert not blocked.allowed and 0 < blocked.retry_after_seconds <= 60
    now[0] = 61
    assert limiter.check("a").allowed


def test_keys_are_independent():
    limiter = InMemorySlidingWindowLimiter(1, 60)
    assert limiter.check("a").allowed
    assert limiter.check("b").allowed
    assert not limiter.check("a").allowed
