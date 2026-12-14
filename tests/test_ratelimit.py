"""Tests for the in-process sliding-window rate limiter."""

from app.ratelimit import SlidingWindowLimiter


def test_limiter_allows_requests_up_to_the_limit() -> None:
    limiter = SlidingWindowLimiter(limit=2, window_seconds=60)

    assert limiter.allow("client", now=0.0)[0] is True
    assert limiter.allow("client", now=1.0)[0] is True

    allowed, retry_after = limiter.allow("client", now=2.0)

    assert allowed is False
    assert retry_after >= 1


def test_limiter_resets_after_the_window() -> None:
    limiter = SlidingWindowLimiter(limit=1, window_seconds=10)

    assert limiter.allow("client", now=0.0)[0] is True
    assert limiter.allow("client", now=5.0)[0] is False
    assert limiter.allow("client", now=11.0)[0] is True


def test_limiter_is_disabled_when_limit_is_zero() -> None:
    limiter = SlidingWindowLimiter(limit=0)

    for _ in range(5):
        assert limiter.allow("client")[0] is True


def test_limiter_tracks_keys_independently() -> None:
    limiter = SlidingWindowLimiter(limit=1, window_seconds=60)

    assert limiter.allow("a", now=0.0)[0] is True
    assert limiter.allow("b", now=0.0)[0] is True
    assert limiter.allow("a", now=1.0)[0] is False
