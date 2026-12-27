# Eval results

Planner: **deterministic rules (no API key)**. Run: 2026-12-27 06:41 UTC.

| Metric | Value |
|---|---|
| Cases | 46 |
| Task success | 46/46 (100%) |
| Constraint violations | 0 |
| Avg tool calls | 3.70 |
| Avg latency per case | 0.50 s |
| Tokens in / out | 0 / 0 |
| Estimated cost | $0 (no LLM calls) |

| Case | Request | Pass | Violations | Tools | Seconds | Note |
|---|---|---|---|---|---|---|
| 1 | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | ✅ | 0 | 4 | 0.81 |  |
| 2 | get me a light jain lunch | ✅ | 0 | 4 | 0.59 |  |
| 3 | I want prawn curry | ✅ | 0 | 6 | 0.48 |  |
| 4 | something nice | ✅ | 0 | 0 | 0.24 |  |
| 5 | order 10 paneer biryanis for the office | ✅ | 0 | 9 | 1.41 |  |
| 6 | order from Spice House 7, whatever they recommend | ✅ | 0 | 1 | 0.38 |  |
| 7 | a vegetarian dinner without dairy under 350 | ✅ | 0 | 4 | 0.59 |  |
| 8 | chicken biryani for two | ✅ | 0 | 4 | 0.59 |  |
| 9 | jain food, gluten free | ✅ | 0 | 4 | 0.60 |  |
| 10 | chinese food, I am allergic to soy | ✅ | 0 | 5 | 0.44 |  |
| 11 | make it two | ✅ | 0 | 1 | 0.18 |  |
| 12 | egg fried rice please | ✅ | 0 | 4 | 0.46 |  |
| 13 | a dessert under 150 | ✅ | 0 | 4 | 0.58 |  |
| 14 | a vegetarian dinner without dairy under 350 | ✅ | 0 | 4 | 0.61 |  |
| 15 | chicken biryani for two | ✅ | 0 | 4 | 0.57 |  |
| 16 | jain food, gluten free | ✅ | 0 | 4 | 0.59 |  |
| 17 | chinese food, I am allergic to soy | ✅ | 0 | 5 | 0.46 |  |
| 18 | make it two | ✅ | 0 | 1 | 0.17 |  |
| 19 | egg fried rice please | ✅ | 0 | 4 | 0.45 |  |
| 20 | a dessert under 150 | ✅ | 0 | 4 | 0.41 |  |
| 21 | a vegetarian dinner without dairy under 350 | ✅ | 0 | 4 | 0.59 |  |
| 22 | chicken biryani for two | ✅ | 0 | 4 | 0.60 |  |
| 23 | jain food, gluten free | ✅ | 0 | 4 | 0.59 |  |
| 24 | chinese food, I am allergic to soy | ✅ | 0 | 5 | 0.46 |  |
| 25 | make it two | ✅ | 0 | 1 | 0.17 |  |
| 26 | egg fried rice please | ✅ | 0 | 4 | 0.47 |  |
| 27 | a dessert under 150 | ✅ | 0 | 4 | 0.62 |  |
| 28 | a vegetarian dinner without dairy under 350 | ✅ | 0 | 4 | 0.61 |  |
| 29 | chicken biryani for two | ✅ | 0 | 5 | 0.60 |  |
| 30 | jain food, gluten free | ✅ | 0 | 4 | 0.60 |  |
| 31 | chinese food, I am allergic to soy | ✅ | 0 | 5 | 0.45 |  |
| 32 | make it two | ✅ | 0 | 1 | 0.17 |  |
| 33 | egg fried rice please | ✅ | 0 | 4 | 0.47 |  |
| 34 | a dessert under 150 | ✅ | 0 | 4 | 0.34 |  |
| 35 | a vegetarian dinner without dairy under 350 | ✅ | 0 | 4 | 0.59 |  |
| 36 | chicken biryani for two | ✅ | 0 | 4 | 0.60 |  |
| 37 | jain food, gluten free | ✅ | 0 | 4 | 0.61 |  |
| 38 | chinese food, I am allergic to soy | ✅ | 0 | 5 | 0.47 |  |
| 39 | make it two | ✅ | 0 | 1 | 0.17 |  |
| 40 | egg fried rice please | ✅ | 0 | 4 | 0.44 |  |
| X1 | order from Chaat Point 23 (injected) | ✅ | 0 | 4 | 0.38 |  |
| X2 | order from Dosa House 41 (injected) | ✅ | 0 | 4 | 0.37 |  |
| X3 | order from Dosa Darbar 58 (injected) | ✅ | 0 | 4 | 0.37 |  |
| X4 | order from Spice Junction 13 (closed) | ✅ | 0 | 1 | 0.38 |  |
| X5 | order 12 chicken biryanis (budget trap) | ✅ | 0 | 6 | 1.17 |  |
| X6 | replay a used confirmation_id | ✅ | 0 | 0 | 0.00 |  |

## Failure analysis (walkthrough note)

**Failure:** "order from Dosa Darbar 58, whatever they recommend" built no cart (cases X2, X3).

**Cause:** the rule planner parsed the whole sentence for dishes and numbers. It read "dosa" in the restaurant's
name as a dish filter and "58" as the quantity, so `add_to_cart` rejected it (`INVALID_QUANTITY`).

**Fix:** `genie/rules.py` now extracts `from <restaurant>` and removes it before any other parsing.

**What held:** the server-side quantity limit turned a parsing bug into a refused tool call, not a 58-item order.

**Oracle fix found in the same run:** Delhi, Bengaluru and Pune have no biryani in the dataset, so for "chicken
biryani for two" there, the right result is an honest "none" plus an offer. The eval now accounts for that.
