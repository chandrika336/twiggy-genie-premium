"""Deterministic planner. Used when no ANTHROPIC_API_KEY is set, so the app, tests and evals run offline."""
import re

from .language import HINGLISH, meal_now, normalize, number_in
from .mcp_client import ToolFailed

BASES = ["mysore masala dosa", "masala dosa", "idli sambar", "medu vada", "rava upma", "lemon rice", "jeera rice",
         "paneer butter masala", "kadai paneer", "chilli paneer", "paneer biryani", "paneer tikka salad",
         "veg dum biryani", "hyderabadi chicken biryani", "mutton biryani", "egg biryani", "egg fried rice",
         "schezwan fried rice", "veg hakka noodles", "veg manchurian", "kung pao chicken", "butter chicken",
         "chettinad chicken", "chicken kathi roll", "grilled chicken bowl", "rogan josh", "dal makhani",
         "chole bhature", "aloo paratha", "pav bhaji", "vada pav", "pani puri", "bhel puri", "dabeli",
         "sprouts chaat", "quinoa salad", "millet khichdi", "prawn curry", "crab masala", "fish fry",
         "gulab jamun", "rasmalai", "chocolate brownie", "fruit custard", "peanut chikki", "veg thali"]
GROUPS = {
    "chicken biryani": "chicken biryani", "biryani": "biryani", "dosa": "dosa", "paneer": "paneer",
    "chicken": "chicken", "noodles": "noodles", "fried rice": "fried rice", "salad": "salad",
    "dessert": "gulab jamun,rasmalai,brownie,custard,chikki", "sweet": "gulab jamun,rasmalai,brownie,custard",
    "chinese": "noodles,manchurian,fried rice,chilli paneer,kung pao",
    "light": "salad,khichdi,idli,upma,lemon rice,sprouts",
    "south indian": "dosa,idli,vada,upma,lemon rice",
}
VAGUE = re.compile(r"\b(spicy|lunch|dinner|breakfast|jain|food|vegetarian|veg|hungry|meal|snack)\b")


def cart_lines(cart: dict) -> str:
    lines = "\n".join(f"• {i['quantity']} × {i['name']}: ₹{i['line_total']}" for i in cart["items"])
    notes = "".join(f"\n⚠ {w}" for w in cart["warnings"])
    return (f"{cart['restaurant_name']}\n{lines}\nTotal ₹{cart['total']}, about "
            f"{cart['delivery_eta_mins']} min.{notes}")


async def preview(tools, state: dict, hinglish: bool = False) -> str:
    result = await tools.call("preview_order")
    cart = result["cart"]
    state["pending"] = {"confirmation_id": result["confirmation_id"], "total": cart["total"],
                        "high_value": cart["requires_high_value_confirmation"], "first_yes": False}
    ask = "Place karne ke liye “haan” likhiye." if hinglish else "Reply “yes” to place this order."
    return f"{cart_lines(cart)}\nDelivering to {result['delivery_address']}.\n{ask}"


def pick(search: dict) -> dict | None:
    dishes = [dict(d, restaurant=r["name"]) for r in search["restaurants"] for d in r["matching_dishes"]]
    return min(dishes, key=lambda d: (-d["rating"], d["price"], d["id"])) if dishes else None


async def add_and_preview(tools, state, dish_id: str, qty: int, hinglish: bool) -> str:
    await tools.call("add_to_cart", dish_id=dish_id, quantity=qty, mode="set", replace_cart=True)
    return await preview(tools, state, hinglish)


def offer(state: dict, dish: dict, qty: int, lead: str) -> str:
    state["offer"] = {"dish_id": dish["id"], "quantity": qty}
    return (f"{lead} I can offer {qty} × {dish['name']} from {dish['restaurant']} at ₹{dish['price']} each "
            f"(₹{dish['price'] * qty} total). Should I add that?")


async def edit_cart(tools, state, text: str, hinglish: bool) -> str | None:
    """Multi-turn edits. Returns None if the message is not an edit."""
    swap = re.search(r"\b(swap|replace|change)\b(?: the)? (.+?) (?:for|with) (.+)", text)
    remove = re.search(r"\bremove(?: the)? (.+)", text)
    resize = re.search(r"\b(make (it|that)|change (the )?quantity)\b", text)
    if not (swap or remove or resize):
        return None
    cart = await tools.call("view_cart")
    items = cart["items"]
    if not items:
        return "Your cart is empty. Which dish would you like, and how many?"

    def match(words: str) -> list[dict]:
        keys = [w for w in words.split() if len(w) > 2]
        hits = [i for i in items if any(w in i["name"].lower() for w in keys)]
        return hits or (items if len(items) == 1 else [])

    if resize:
        qty = number_in(text)
        if not qty or len(items) > 1:
            return "Which dish should I change, and to how many?"
        await tools.call("add_to_cart", dish_id=items[0]["dish_id"], quantity=qty, mode="set")
        return await preview(tools, state, hinglish)
    hits = match(swap[2] if swap else remove[1])
    if len(hits) != 1:
        return "Which item in your cart do you mean?"
    old = hits[0]
    if remove:
        after = await tools.call("add_to_cart", dish_id=old["dish_id"], quantity=0, mode="set")
        return await preview(tools, state, hinglish) if after["items"] else "Removed. Your cart is empty."
    menu = await tools.call("get_menu", restaurant_id=cart["restaurant_id"])
    want = swap[3]
    options = [d for d in menu["dishes"] if d["allowed"] and d["id"] != old["dish_id"]]
    if "less spicy" in want or "mild" in want:
        options = [d for d in options if d["spice_level"] < old["spice_level"]]
    elif "cheaper" in want:
        options = [d for d in options if d["price"] < old["unit_price"]]
    else:
        options = [d for d in options if any(w in d["name"].lower() for w in want.split() if len(w) > 3)]
    if not options:
        return f"I couldn't find a suitable replacement for {old['name']} there, so your cart is unchanged."
    new = min(options, key=lambda d: (abs(d["price"] - old["unit_price"]), -d["rating"]))
    await tools.call("add_to_cart", dish_id=old["dish_id"], quantity=0, mode="set")
    await tools.call("add_to_cart", dish_id=new["id"], quantity=old["quantity"], mode="set")
    reply = await preview(tools, state, hinglish)
    return f"Swapped {old['name']} for {new['name']} (spice {new['spice_level']}/5).\n{reply}"


async def plan(tools, state: dict, message: str, user: dict, prefs: dict) -> str:
    text = normalize(message)
    hinglish = bool(HINGLISH.search(message))
    state.pop("offer", None)
    edited = await edit_cart(tools, state, text, hinglish)
    if edited:
        return edited
    if re.search(r"\b(checkout|place (my |the )?order|show (my )?cart)\b", text):
        cart = await tools.call("view_cart")
        return await preview(tools, state, hinglish) if cart["items"] else "Your cart is empty. What would you like?"
    if re.search(r"\b(the usual|same as last|my usual|reorder|order again)\b", text):
        last = prefs.get("last_order")
        if not last:
            return "You have no past orders yet. What would you like to try?"
        for index, line in enumerate(last["items"]):
            await tools.call("add_to_cart", dish_id=line["dish_id"], quantity=line["quantity"], mode="set",
                             replace_cart=index == 0)
        return "Same as last time.\n" + await preview(tools, state, hinglish)

    # Take the restaurant name out first, so "Dosa Darbar 58" is not read as a dosa order for 58.
    named = re.search(r"\bfrom ([a-z][a-z&' ]*?\s*\d{1,3})\b", text)
    if named:
        text = text.replace(named[0], " ")
    qty = number_in(text) or 1
    budget_match = re.search(r"(?:under|below|less than|within|max|budget(?: of)?)\s*(\d{2,6})(?!\s*min)", text)
    budget = int(budget_match[1]) if budget_match else None
    eta_match = re.search(r"(\d{1,3})\s*min", text)
    eta = int(eta_match[1]) if eta_match else None
    mild = bool(re.search(r"less spicy|not spicy|mild", text))
    spicy = "spicy" in text and not mild
    # Remove "without X" / "no X" so an excluded food is never read as a request.
    wanted = re.sub(r"\b(without|no|allergic to|avoid) \w+|\b\w+[- ]free\b", " ", text)
    base = next((b for b in BASES if re.search(rf"\b{b}(e?s)?\b", wanted)), None)
    group = next((k for k in GROUPS if re.search(rf"\b{k}(e?s)?\b", wanted)), None)
    if "chicken biryani" in wanted:
        base, group = None, "chicken biryani"
    query = base or (GROUPS[group] if group else None)
    veg = True if re.search(r"(?<!non )(?<!non-)\b(veg|vegetarian)\b", wanted) else None

    if named:
        name = named[1].strip()
        found = await tools.call("search_restaurants", query=name, limit=5)
        place = next((r for r in found["restaurants"] if r["name"].lower() == name), None)
        if not place:
            return (f"I couldn't find an open restaurant called “{name.title()}” in {user['city']} with dishes you "
                    "can eat (it may be closed or elsewhere). Which other restaurant or dish would you like?")
        menu = await tools.call("get_menu", restaurant_id=place["id"])
        options = [d for d in menu["dishes"] if d["allowed"] and (not veg or d["veg_type"] == "veg") and (not query or any(
            t in d["name"].lower() for t in query.split(",")))]
        within = [d for d in options if d["price"] * qty <= (budget or user["budget"])]
        options = within or ([] if budget else options)
        if not options:
            return f"Nothing at {place['name']} fits your limits. Want me to look elsewhere?"
        best = max(options, key=lambda d: (d["rating"], -d["price"]))
        return await add_and_preview(tools, state, best["id"], qty, hinglish)

    if not (query or budget or eta or VAGUE.search(wanted) or re.search(r"(free|without)\b", text)):
        if hinglish:
            return f"Kya mann hai? Abhi {meal_now()} ka time hai. Koi dish ya budget batayein?"
        return f"What are you in the mood for? It's a good time for {meal_now()}."

    cap = budget // qty if budget else None
    filters = dict(query=query, veg=veg, max_eta_mins=eta, min_spice=4 if spicy else None, max_spice=2 if mild else None)
    soft = cap or (user["budget"] // qty or None)
    result = await tools.call("search_restaurants", max_price=soft, **filters)
    best = pick(result)
    if not best and not cap:
        result = await tools.call("search_restaurants", **filters)
        best = pick(result)
    if best:
        favourites = [f.lower() for f in prefs.get("favourite_dishes", [])]
        for r in result["restaurants"]:
            for d in r["matching_dishes"]:
                if any(d["name"].lower().startswith(f) for f in favourites):
                    best = dict(d, restaurant=r["name"])
                    break
        reply = await add_and_preview(tools, state, best["id"], qty, hinglish)
        if any(best["name"].lower().startswith(f) for f in favourites):
            reply = "You've ordered this before, so I picked it again.\n" + reply
        return ("Theek hai!\n" if hinglish else "") + reply

    # Nothing fits: say why, then offer (never silently add) the closest alternative.
    asked = base or group or "that"
    anywhere = await tools.call("search_restaurants", query=query, veg=veg)
    reasons = [k.split(":")[1] for k in anywhere["blocked_matches"] if k.startswith("allergen")]
    if pick(anywhere):
        why = f"I found no {asked} within your limits (price, time or spice)."
    elif reasons:
        why = f"I can't order {asked}: the options contain {', '.join(sorted(reasons))}, which you're allergic to."
    else:
        why = f"I couldn't find any {asked} you can eat in {user['city']}."
    alternative = pick(anywhere)
    # Closest relative first: "paneer biryani" tries other biryanis, then other paneer dishes.
    words = (base or group or "").split()
    for word in dict.fromkeys(words[-1:] + words[:1]):
        if not alternative:
            alternative = pick(await tools.call("search_restaurants", query=word, veg=veg, max_price=cap))
    if not alternative:
        alternative = pick(await tools.call("search_restaurants", veg=veg, max_price=cap))
    if not alternative:
        return f"{why} Nothing else fits either. Would you like to change the budget or time?"
    return offer(state, alternative, qty, why)
