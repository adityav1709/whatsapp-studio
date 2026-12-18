# WhatsApp Studio progress

Updated 18 Dec 2026. This page records what shipped recently and what is still blocked. The code named here already lives on main. Recent December sessions were checks and monitoring, not new features, so this file makes that progress visible in one place.

## Shipped in the last build stretch

1. Postgres storage, so bookings survive a redeploy when DATABASE_URL is set.
2. Many shops on one install, with each shop kept apart in the database and routed by its WhatsApp number.
3. Owner setup and onboarding forms, so a prospect can add services, prices, durations and hours without editing code.
4. Dashboard auth per shop, with a master password opening a shop picker.
5. Owner ping on handoff, with quiet hours queueing, one morning catch up, and retries when Meta fails for a short while.
6. Template filing pack with exact copy for both templates and ping fallbacks.
7. Phone width fixes, so stats, hero, booking lines and setup rows read cleanly on a small screen.
8. Draft failure now says why it failed and offers one retry.
9. Number check at setup, showing the number back before it is trusted.
10. Test suite pinned where time of day made it flaky, so it stays green at night too.

## December state

1. Local merge finished 10 Dec 2026. Tests: 715 pass, 8 skipped.
2. Remote main and local main hold identical code. The local merge commit itself has not been pushed, because the connector cannot carry local git history.
3. Live demo checked healthy through 18 Dec 2026, demo mode on, database mode json.
4. No real owner has used it or paid yet. Buyability is still unproven.

## Still blocked

1. Meta template approval.
2. Snips Salon prices.
3. Live LLM key on Render still needs a real reply to prove it.
4. Render Postgres and removing demo mode stay as owner calls, not silent changes.

## Rule from 18 Dec 2026

Studio changes go through a pull request from now on. No more direct pushes to main.
