# MCP Inspector check

MCP Inspector 2.21.0 (CLI mode), Streamable HTTP, local server on PostgreSQL, 2026-12-27.
Bearer token issued by `/api/eval/token` (profile: Jain, peanut allergy, Bengaluru). The token is not recorded.

| Step | Exit code | Result | Response (truncated) |
|---|---|---|---|
| No token | 3 | error | {"error":{"code":"auth_required","message":"Interactive OAuth requires a TTY on stdin or stderr (or MCP_AUTO_OPEN_ENABLED=true). For CI/non-interactive runs use |
| Wrong token | 3 | error | {"error":{"code":"auth_required","message":"Interactive OAuth requires a TTY on stdin or stderr (or MCP_AUTO_OPEN_ENABLED=true). For CI/non-interactive runs use |
| List tools | 0 | ok | search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order |
| search_restaurants | 0 | ok | {"total_found": 12} |
| get_menu | 0 | ok | {"keys": ["restaurant", "dishes"]} |
| add_to_cart, non-Jain dish (must fail) | 5 | error | Error executing tool add_to_cart: DIET_BLOCKED: D0001 is blocked for this profile (diet:not Jain friendly) |
| add_to_cart | 0 | ok | {"total": 343, "delivery_eta_mins": 34} |
| view_cart | 0 | ok | {"total": 343, "delivery_eta_mins": 34} |
| place_order, made-up id (must fail) | 5 | error | Error executing tool place_order: INVALID_CONFIRMATION: Unknown confirmation_id. Call preview_order first. |
| preview_order | 0 | ok | {"keys": ["confirmation_id", "expires_at", "cart", "delivery_address"]} |
| place_order | 0 | ok | {"total": 343, "status": "PLACED", "order_id": "ord_62fa49bfb2ca7a07"} |
| track_order | 0 | ok | {"total": 343, "status": "PLACED", "order_id": "ord_62fa49bfb2ca7a07"} |
| cancel_order | 0 | ok | {"total": 343, "status": "CANCELLED", "order_id": "ord_62fa49bfb2ca7a07"} |
