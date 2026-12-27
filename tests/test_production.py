"""Settings used in production."""
from pathlib import Path

from twiggy import config, ratelimit


def test_eval_token_is_rate_limited(http, monkeypatch):
    ratelimit._hits.clear()
    monkeypatch.setattr(config, "EVAL_TOKEN_PER_MINUTE", 2)
    monkeypatch.setattr(config, "EVAL_TOKEN_TOTAL_PER_MINUTE", 3)

    def ask(address):
        return http.post("/api/eval/token", json={}, headers={"X-Forwarded-For": address}).status_code

    assert [ask("10.0.0.1") for _ in range(3)] == [200, 200, 429]
    assert [ask("10.0.0.2"), ask("10.0.0.3")] == [200, 429]  # total cap
    ratelimit._hits.clear()


def test_order_controls_can_be_disabled(http, make_user, monkeypatch):
    monkeypatch.setattr(config, "TEST_HOOKS", False)
    user = make_user()
    for action in ("advance", "reset"):
        assert http.post(f"/api/orders/ord_x/{action}", headers=user).status_code == 404


def test_render_settings():
    text = (Path(__file__).resolve().parents[1] / "render.yaml").read_text(encoding="utf-8")
    assert 'key: ENABLE_TEST_HOOKS\n        value: "false"' in text
