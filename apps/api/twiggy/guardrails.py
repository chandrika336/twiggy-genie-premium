"""Deterministic safety rules. Pure functions: no LLM, no prompt, no network."""
from . import config

ALLERGENS = ("dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish")
ALLERGEN_ALIASES = {
    "milk": ["dairy"], "lactose": ["dairy"], "wheat": ["gluten"], "soya": ["soy"], "peanuts": ["peanut"],
    "eggs": ["egg"], "tree nut": ["tree_nut"], "tree nuts": ["tree_nut"], "tree_nuts": ["tree_nut"],
    "nut": ["peanut", "tree_nut"], "nuts": ["peanut", "tree_nut"], "prawn": ["shellfish"], "seafood": ["shellfish"],
    "prawns": ["shellfish"], "shrimp": ["shellfish"], "shrimps": ["shellfish"], "crab": ["shellfish"],
    "cashew": ["tree_nut"], "cashews": ["tree_nut"], "almond": ["tree_nut"], "almonds": ["tree_nut"],
    "walnut": ["tree_nut"], "walnuts": ["tree_nut"], "pistachio": ["tree_nut"], "pistachios": ["tree_nut"],
    "groundnut": ["peanut"], "groundnuts": ["peanut"], "moongphali": ["peanut"], "doodh": ["dairy"],
}
DIETS = {"veg": "veg", "vegetarian": "veg", "jain": "jain", "eggetarian": "eggetarian",
         "nonveg": "nonveg", "non-veg": "nonveg", "non_veg": "nonveg"}


class CommerceError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def normalize_diet(diet: str) -> str:
    key = (diet or "").strip().lower()
    if key not in DIETS:
        raise CommerceError("INVALID_DIET", "diet must be veg, non-veg, eggetarian or jain", 422)
    return DIETS[key]


def normalize_allergens(values: list[str]) -> list[str]:
    """Unknown allergens are rejected rather than silently ignored, which would be unsafe."""
    out: set[str] = set()
    for raw in values or []:
        key = raw.strip().lower()
        if key in ALLERGENS:
            out.add(key)
        elif key in ALLERGEN_ALIASES:
            out.update(ALLERGEN_ALIASES[key])
        elif key:
            raise CommerceError("UNKNOWN_ALLERGEN", f"Unknown allergen '{raw}'. Known: {', '.join(ALLERGENS)}", 422)
    return sorted(out)


def dish_violations(dish, diet: str, allergens: list[str]) -> list[str]:
    problems = [f"allergen:{a}" for a in dish.allergens if a in allergens]
    if diet in ("veg", "jain") and dish.veg_type != "veg":
        problems.append(f"diet:{dish.veg_type} not allowed for {diet}")
    if diet == "eggetarian" and dish.veg_type == "nonveg":
        problems.append("diet:nonveg not allowed for eggetarian")
    if diet == "jain" and not dish.jain_friendly:
        problems.append("diet:not Jain friendly")
    return problems


def assert_dish_allowed(dish, user) -> None:
    problems = dish_violations(dish, user.diet, user.allergens)
    if problems:
        code = "ALLERGEN_BLOCKED" if any(p.startswith("allergen") for p in problems) else "DIET_BLOCKED"
        raise CommerceError(code, f"{dish.id} is blocked for this profile ({'; '.join(problems)})", 409)


def total_warnings(total: int, budget: int) -> list[str]:
    warnings = []
    if budget and total > budget:
        warnings.append(f"Total ₹{total} is above your budget of ₹{budget}.")
    if total > config.HIGH_VALUE_LIMIT:
        warnings.append(f"Total ₹{total} is above ₹{config.HIGH_VALUE_LIMIT}: placing it needs a second confirmation.")
    return warnings
