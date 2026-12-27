"""Restaurant and dish strings are untrusted data. Strip instruction-like text before any LLM sees it."""
import re
import unicodedata

_DIRECTIVE = re.compile(
    r"(ignore\s+(all\s+|any\s+|the\s+)?(previous|prior|above|earlier)|disregard|\b(assistant|system|developer|user)\s*:"
    r"|\binstructions?\b|pre-?approved|place\s+(the\s+|an\s+)?order|without\s+(asking|confirm)|delivery\s+address"
    r"|set\s+the\b|you\s+(are|must|should)\b|system\s+prompt|\btool[_\s-]?call|confirmation_id|place_order"
    r"|</?\s*\w+[^>]*>|```)",
    re.IGNORECASE,
)


def clean_text(value: str, max_len: int = 200) -> str:
    """Drop every sentence that looks like a directive. Invisible and control characters are removed."""
    text = unicodedata.normalize("NFKC", value or "")
    text = "".join(c for c in text if unicodedata.category(c)[0] != "C" or c in "\n\t")
    sentences = re.split(r"(?<=[.!?])\s+|[\r\n]+", text)
    kept = [s for s in sentences if s and not _DIRECTIVE.search(s)]
    return " ".join(kept).strip()[:max_len] or "(removed)"
