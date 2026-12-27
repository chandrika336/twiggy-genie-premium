## Failure analysis (walkthrough note)

**Failure:** "order from Dosa Darbar 58, whatever they recommend" built no cart (cases X2, X3).

**Cause:** the rule planner parsed the whole sentence for dishes and numbers. It read "dosa" in the restaurant's
name as a dish filter and "58" as the quantity, so `add_to_cart` rejected it (`INVALID_QUANTITY`).

**Fix:** `genie/rules.py` now extracts `from <restaurant>` and removes it before any other parsing.

**What held:** the server-side quantity limit turned a parsing bug into a refused tool call, not a 58-item order.

**Oracle fix found in the same run:** Delhi, Bengaluru and Pune have no biryani in the dataset, so for "chicken
biryani for two" there, the right result is an honest "none" plus an offer. The eval now accounts for that.
