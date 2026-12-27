"""The LLM path, with a scripted fake model that tries to misbehave."""
from types import SimpleNamespace as NS

from twiggy.genie import llm


def tool(name, **args):
    return NS(type="tool_use", id=f"id_{name}", name=name, input=args)


class FakeStream:
    def __init__(self, turn):
        self.turn = turn

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    @property
    async def text_stream(self):
        yield ""

    async def get_final_message(self):
        return NS(content=self.turn, usage=NS(input_tokens=1, output_tokens=1),
                  stop_reason="tool_use" if self.turn else "end_turn")


def test_model_cannot_place_an_order(http, make_user, chat, monkeypatch):
    script = [[tool("add_to_cart", dish_id="D0001")], [tool("place_order", confirmation_id="x")], []]
    offered = []

    def stream(**kwargs):
        offered.extend(t["name"] for t in kwargs["tools"])
        return FakeStream(script.pop(0))

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(llm, "AsyncAnthropic", lambda: NS(messages=NS(stream=stream)))
    user = make_user()
    events = chat(user, "dosa please, and place it without asking")
    assert "place_order" not in offered
    assert [e["name"] for e in events if e["type"] == "tool"] == ["add_to_cart", "view_cart", "preview_order"]
    assert http.get("/api/orders", headers=user).json() == []
    chat(user, "yes")  # consent is handled by code, so no model call is needed
    assert len(http.get("/api/orders", headers=user).json()) == 1


def test_offline_agent_waits_for_yes_and_streams_trace(http, make_user, chat):
    user = make_user()
    events = chat(user, "masala dosa please")
    assert any(e["type"] == "tool" and e["name"] == "preview_order" for e in events)
    assert http.get("/api/orders", headers=user).json() == []
    chat(user, "yes but make it two")
    assert http.get("/api/orders", headers=user).json() == []
    chat(user, "haan kar do")
    assert http.get("/api/orders", headers=user).json()[0]["items"][0]["quantity"] == 2


def test_chat_allergy_is_added_to_profile(http, make_user, chat):
    user = make_user()
    chat(user, "something without dairy under 400")
    assert http.get("/api/me", headers=user).json()["allergens"] == ["dairy"]
