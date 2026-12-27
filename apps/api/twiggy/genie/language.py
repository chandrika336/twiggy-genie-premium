"""Small deterministic parsing helpers, including the Hinglish bonus."""
import re
from datetime import datetime

from ..guardrails import ALLERGEN_ALIASES, ALLERGENS
from ..services import IST

YES = re.compile(r"^\s*(yes|yeah|yep|yup|sure|ok(ay)?|confirm(ed)?|go ahead|do it|place( it| the order| order)?|"
                 r"haan( ji)?|han|ha ji|ji haan|theek hai|kar do|order kar do)"
                 r"([\s,]+(yes|please|confirm(ed)?|go ahead|place( it| the order| order)?|kar do|ji))*[\s.!]*$", re.I)
NO = re.compile(r"^\s*(no|nope|nah|nahi|nahin|mat karo|don'?t|stop|cancel( it)?|not now)[\s,.!]*(thanks|please)?[\s.!]*$", re.I)
HINGLISH = re.compile(r"\b(chahiye|mangwao|mangao|khana|khaana|teekha|meetha|bina|andar|haan|nahi|bhai|kar do|"
                      r"kuch|accha|acha|wala|kahan|hai)\b", re.I)
_REPLACE = [(r"\bkam (teekha|spicy|tikha)\b", "less spicy"), (r"\b(teekha|tikha)\b", "spicy"),
            (r"\b(meetha|mitha)\b", "dessert"), (r"\bke andar\b|\bse kam\b|\btak\b", "max"), (r"\bek\b", "one"),
            (r"\bteen\b", "three"), (r"\bchaar\b", "four"), (r"\bpaanch\b", "five"),
            (r"\bdo(?= (plate|chicken|paneer|veg|masala|mutton|egg|prawn|biryani|dosa|vada)\b)", "two"),
            (r"\bbina (\w+)", r"without \1"), (r"(\d+) max\b", r"under \1")]
NUMBERS = {w: i for i, w in enumerate(
    "one two three four five six seven eight nine ten eleven twelve".split(), start=1)}


def normalize(message: str) -> str:
    text = message.lower().replace("₹", " ").replace("rs.", " ")
    for pattern, replacement in _REPLACE:
        text = re.sub(pattern, replacement, text)
    return text


def stated_allergens(message: str) -> list[str]:
    """Allergies mentioned in chat. These are only ever ADDED to the profile, never removed."""
    text = normalize(message)
    words = sorted([*ALLERGENS, *ALLERGEN_ALIASES], key=len, reverse=True)
    any_word = "(?:" + "|".join(map(re.escape, words)) + ")"
    sep = r"(?:\s*,\s*(?:(?:and|or|aur)\s+)?|\s+(?:and|or|aur)\s+|\s*[&/]\s*)"
    chain = rf"(?:{any_word}{sep})*"  # the earlier items of "peanuts, soy and milk"
    lead = (r"(?:no|without|allergic to|allerg(?:y|ies) to|allerg(?:y|ies)\s*:|avoid|intolerant to|"
            r"(?:can'?t|cannot|can not) (?:eat|have|digest|tolerate)|react(?:s)? (?:badly )?to|sensitive to|"
            r"not allowed to (?:eat|have)|stay(?:ing)? away from)")
    tail = (r"(?:[\s-]*(?:se\s+)?(?:free|allerg\w*|intoleran\w*)|"
            r"\s+(?:makes? me (?:sick|ill|vomit)|gives? me (?:a |an )?(?:rash|reaction|hives|allergy)|"
            r"(?:doesn'?t|don'?t|does not|do not) (?:suit|agree with) me|upsets? my stomach|"
            r"(?:is|are) bad for me|suit nahi (?:karta|karti|hota)|se (?:problem|dikkat) (?:hai|hoti hai)))\b")
    found: set[str] = set()
    for pattern in (rf"\b{lead}\s*(?:\w+\s+(?:and|or)\s+)?{chain}{any_word}\b",
                    rf"\b{chain}{any_word}{tail}"):
        for match in re.finditer(pattern, text):
            for word in re.findall(rf"\b{any_word}\b", match[0]):
                found.update(ALLERGEN_ALIASES.get(word, [word]))
    return sorted(found)


def stated_diet(message: str) -> str | None:
    """Jain or eggetarian asked for in chat. The agent only ever uses this to make the profile stricter."""
    text = message.lower()
    for diet in ("jain", "eggetarian"):
        if re.search(rf"\b(?:not|non)[\s-]+{diet}\b", text):
            continue
        if re.search(rf"\b(?:i am|i'm|im|main|we are|we're)\s+(?:a\s+|strictly\s+)?{diet}\b"
                     rf"|\b{diet}\s+(?:food|meal|breakfast|lunch|dinner|snack|options?|only|khana)\b", text):
            return diet
    return None


def number_in(text: str) -> int | None:
    cleaned = re.sub(r"(under|below|less than|within|max|budget)\s*\d+|\d+\s*(min\w*|rupees)", " ", text)
    match = re.search(r"\b(\d{1,2}|" + "|".join(NUMBERS) + r")\b", cleaned)
    if not match:
        return None
    return int(match[1]) if match[1].isdigit() else NUMBERS[match[1]]


def meal_now(now: datetime | None = None) -> str:
    hour = (now or datetime.now(IST)).hour
    if 5 <= hour < 11:
        return "breakfast (idli sambar, masala dosa or upma)"
    if 11 <= hour < 16:
        return "lunch (a thali, biryani or a light bowl)"
    if 16 <= hour < 19:
        return "an evening snack (chaat, vada pav or something sweet)"
    return "dinner (biryani, a paneer curry or noodles)"
