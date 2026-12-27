"""One chat turn. Consent, allergy capture and the high-value gate are code, whichever planner runs."""
import asyncio
import os
import re
import time

from .. import services
from ..db import ChatSession, Confirmation, User, session_scope
from . import llm, rules
from .language import HINGLISH, NO, YES, meal_now, stated_allergens, stated_diet
from .mcp_client import ToolFailed, connect


# Public deployments: cap paid model turns per day, then fall back to the free rule planner.
_llm_usage: dict[str, int] = {}


def _llm_allowed() -> bool:
    if not os.getenv("ANTHROPIC_API_KEY"):
        return False
    day = time.strftime("%Y-%m-%d")
    _llm_usage[day] = _llm_usage.get(day, 0) + 1
    return _llm_usage[day] <= int(os.getenv("GENIE_DAILY_LLM_TURNS", "300"))


def _load(user_id: str, session_id: str) -> tuple[dict, dict]:
    with session_scope() as s:
        row = s.get(ChatSession, (session_id, user_id))
        u = s.get(User, user_id)
        profile = {"diet": u.diet, "allergens": u.allergens, "budget": u.budget, "city": u.city}
        return dict(row.state) if row else {}, profile


def _save(user_id: str, session_id: str, state: dict) -> None:
    with session_scope() as s:
        s.merge(ChatSession(id=session_id, user_id=user_id, state=state))


def _add_allergens(user_id: str, found: list[str]) -> list[str]:
    with session_scope() as s:
        user = s.get(User, user_id)
        new = [a for a in found if a not in user.allergens]
        if new:
            user.allergens = sorted({*user.allergens, *new})
            s.query(Confirmation).filter_by(user_id=user_id, used_at=None).delete()
        return new


def _tighten_diet(user_id: str, diet: str | None) -> str | None:
    rank = {"nonveg": 0, "eggetarian": 1, "veg": 2, "jain": 3}
    with session_scope() as s:
        user = s.get(User, user_id)
        if not diet or rank[diet] <= rank[user.diet]:
            return None
        user.diet = diet
        s.query(Confirmation).filter_by(user_id=user_id, used_at=None).delete()
        return diet


async def _respond(user_id: str, session_id: str, message: str, tools, emit) -> None:
    collected: list[str] = []

    async def send(event: dict) -> None:
        if event["type"] == "text":
            collected.append(event["delta"])
        await emit(event)

    async def say(text: str) -> None:
        for chunk in re.findall(r"\S+\s*", text):
            await send({"type": "text", "delta": chunk})
            await asyncio.sleep(0.01)

    state, user = _load(user_id, session_id)
    new_allergens = _add_allergens(user_id, stated_allergens(message))
    if new_allergens:
        state["pending"] = None
        user["allergens"] = sorted({*user["allergens"], *new_allergens})
        await say(f"I've added {', '.join(new_allergens)} to your allergy profile.\n")
    new_diet = _tighten_diet(user_id, stated_diet(message))
    if new_diet:
        state["pending"] = state["offer"] = None
        user["diet"] = new_diet
        await say(f"I've set your diet to {new_diet}. You can change it in your profile.\n")
    pending, offered = state.get("pending"), state.get("offer")
    hinglish = bool(HINGLISH.search(message))
    try:
        if pending and YES.match(message):
            if pending["high_value"] and not pending["first_yes"]:
                try:
                    await tools.call("place_order", confirmation_id=pending["confirmation_id"])
                except ToolFailed as err:
                    found = re.search(r"cnf2_[\w-]+", str(err))
                    if not found:
                        raise
                    pending["confirmation_id"] = found.group()
                pending["first_yes"] = True
                await say(f"Please confirm once more: ₹{pending['total']} is above ₹2,000. "
                          "Reply “yes” again to place it.")
            else:
                state["pending"] = None
                order = await tools.call("place_order", confirmation_id=pending["confirmation_id"],
                                         confirm_high_value=pending["first_yes"])
                await emit({"type": "order", "order": order})
                await say(f"Order placed with {order['restaurant_name']}: ₹{order['total']}, about "
                          f"{order['eta_mins']} min. You can follow it in the tracker.")
        elif pending and NO.match(message):
            state["pending"] = None
            await say("Okay, I haven't placed it. Your cart is still here if you want changes.")
        elif offered and YES.match(message):
            state["offer"] = None
            await say(await rules.add_and_preview(tools, state, offered["dish_id"], offered["quantity"], hinglish))
        elif offered and NO.match(message):
            state["offer"] = None
            await say("No problem. What would you like instead?")
        elif re.search(r"\b(track|where('s| is) my|order status|kahan)\b|\bcancel\b.*\border\b", message, re.I):
            orders = services.list_orders(user_id)
            if not orders:
                await say("You have no orders yet.")
            else:
                name = "cancel_order" if "cancel" in message.lower() else "track_order"
                order = await tools.call(name, order_id=orders[0].order_id)
                await emit({"type": "order", "order": order})
                await say(f"Your order from {order['restaurant_name']} is {order['status'].replace('_', ' ').lower()}.")
        else:
            state["pending"] = None  # a new request voids the old consent question
            prefs = services.preferences(user_id)
            if _llm_allowed():
                await llm.plan(tools, state, message, user, prefs, send, meal_now())
                cart = await tools.call("view_cart") if state.pop("dirty", False) else None
                if cart and cart["items"]:
                    await say("\n\n" + await rules.preview(tools, state, hinglish))
                elif state.get("pending"):
                    cart = await tools.call("view_cart")
                    await say(f"\n\n{rules.cart_lines(cart)}\nReply “yes” to place this order.")
            else:
                await say(await rules.plan(tools, state, message, user, prefs))
    except ToolFailed as err:
        state["pending"] = None
        await say(f"I couldn't do that. {str(err).split(': ', 1)[-1]}")
    history = [*state.get("history", []), {"role": "user", "content": message},
               {"role": "assistant", "content": "".join(collected) or "(done)"}]
    state["history"] = history[-12:]
    _save(user_id, session_id, state)


async def run_turn(user_id: str, token: str, session_id: str, message: str):
    """Yield events while the turn runs in its own task, so MCP's task groups stay in one task."""
    queue: asyncio.Queue = asyncio.Queue()

    async def work() -> None:
        try:
            async with connect(token, queue.put) as tools:
                await _respond(user_id, session_id, message, tools, queue.put)
        finally:
            await queue.put(None)

    task = asyncio.create_task(work())
    while (event := await queue.get()) is not None:
        yield event
    await task
