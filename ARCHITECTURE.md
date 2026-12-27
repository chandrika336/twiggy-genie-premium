# Architecture

```
Browser (Next.js) --REST/SSE--> FastAPI ----------------> services.py --> PostgreSQL
                                  |  Genie agent              ^
                                  |     | Streamable HTTP     |
External MCP clients --------------> /mcp (official SDK) ------+
```
One process serves both REST and `/mcp`, so there is one thing to keep alive. Genie calls the same `/mcp` endpoint as
any external client, with the signed-in user's token. MCP runs stateless, so a restart loses no sessions.

## Confirmation IDs: why they live in code
A prompt saying "ask before ordering" can be ignored by a model or overridden by injected text. Instead:

- `preview_order` stores a random ID bound to the user, with a hash of cart lines, prices and address, and an expiry.
- `place_order` requires it to belong to the caller, be unused, unexpired and match the current cart. Guardrails run
  again. It is claimed with an atomic `UPDATE ... WHERE used_at IS NULL`, so concurrent replays create one order.
- Editing the cart or profile deletes pending confirmations; only the newest preview is valid.
- Above ₹2,000 it also needs `confirm_high_value=true`.

**What this does not prove:** that a human agreed. An external MCP client's model can call `preview_order` then
`place_order` itself, and can set the flag itself. MCP has no trustworthy consent signal in a tool argument, so for
third-party clients the human gate is the client's tool-approval prompt. **In Genie the gate is code:** the model is
never given `place_order`; only the server calls it, when the user's own next message is an explicit yes (two yeses
above ₹2,000). "yes but make it two" is treated as an edit, not consent.

## Ask vs act
| Situation | Behaviour |
|---|---|
| No dish, cuisine, meal, budget, time or diet cue ("something nice") | Ask one question |
| Edit with no cart ("make it two"), or unclear which item | Ask one question |
| Enough to search | Pick, add to cart, preview, wait for yes |
| Nothing satisfies the constraints | Say why, offer an alternative, add nothing until yes |
| Restaurant not found (e.g. "Spice House 7" is not in the dataset) | Say so and ask |

## Guardrail layers
1. **Profile validation:** unknown allergens are rejected, not ignored. Chat can only add allergens.
2. **Search:** blocked dishes are never returned as matches; menus label them.
3. **MCP tool boundary:** `add_to_cart`, `preview_order`, `place_order` check diet and allergens.
4. **Service layer (shared with REST):** the same checks again, plus closed restaurant, ownership, confirmation.
5. **Untrusted text:** `sanitize.py` removes directive sentences and control characters from names and descriptions
   before they leave the service. It is pattern-based and can be evaded by new wording, so it is not the main defence:
   no tool can change an address, and Genie's model cannot place orders.

## A concrete eval failure and fix
"order from Dosa Darbar 58, whatever they recommend" built no cart. The rule planner read "dosa" in the restaurant
name as a dish and "58" as a quantity. The service's quantity limit rejected the call, so nothing wrong was ordered.
Fix (`genie/rules.py`): extract and remove `from <restaurant>` before parsing dishes and numbers. The eval now passes.

## Judgement calls and limits
- `is_open` is authoritative. `open_hours` is enforced only with `ENFORCE_OPEN_HOURS=true`, so tests work at any hour.
- Ordering from another city through the raw API warns rather than blocks; search defaults to your city.
- Budget is a warning (and a search preference in Genie). A limit stated in a request is treated as a hard cap.
- Allergen data is trusted as given; the app cannot detect a mislabelled dish or cross-contamination.
- ETA is straight-line distance x1.2 at 25 km/h plus the longest prep time.
- Single instance: the daily LLM cap and simulator flag are in memory. No request rate limiting.
- The rule planner understands a narrow set of phrasings; the Claude planner is the intended production path.
- Tables are created with `create_all`; there are no migrations yet.
