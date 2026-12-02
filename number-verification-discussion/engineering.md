# Phone number verification — engineering brief

Session 30, Sat Nov 28 2026. The gap: /onboard accepts any 10-digit
Indian mobile that passes the shape check, including a typo that still
looks valid and someone else's number. Nothing checks the number is a
real WhatsApp number, or that the typer controls it.

## What exists today

`config.py::normalize_onboarding_phone` requires 10 digits starting
6 to 9, and `validate_onboarding_profile` requires the number typed
twice and matching. That catches a slip of the finger, not a wrong
number typed twice. POST `/onboard` (`app.py`) validates, pings
Aditya once per number per day on Telegram (`onboard_ping_due`),
and shows a confirmation page; `/onboard/download` revalidates and
returns the profile JSON. Nothing is stored.
`send.py::WhatsAppSender` (Graph API v21.0, stdlib urllib) sends
text and templates when `WHATSAPP_TOKEN` + `PHONE_NUMBER_ID` are
set; otherwise no sender, `Studio.live` False. The owner handoff
ping template (v0.4b) still awaits Meta approval.
Decisive fact: the Cloud API has no endpoint that answers "is this
number on WhatsApp"; the old on-premise /contacts endpoint sunset in
October 2025. The only Meta-side signal is a failed send (error
131030 / 131026), which also covers other causes.

## (a) Format + confirm only — status quo

Proves the number is shaped like an Indian mobile and she typed the
same digits twice. Nothing more. Costs nothing, works in demo mode.
Already shipped in `config.py`. Limit: a digit transposed twice, or
a neighbour's number, still passes, and the bot then answers
customers on a number she does not own. It surfaces later, at the
self-test line (`app.py::self_test_line`).

## (b) WhatsApp code challenge through the live send path

Proves the number is on WhatsApp and the typer can read messages on
it: the strongest claim here. After a valid submit, the server
sends a short code (stdlib `secrets`) by template through
`send.py::send_template`, and holds the download behind a second
form where she types it back. The code lives in memory with an
expiry.
Costs: a new Meta template for the code (the handoff template does
not fit), so it waits on Meta approval like the owner ping; the live
sender; a small state machine in `app.py`. Breaks in demo mode and
without a token: no sender, so no code can go out. Say so and fall
back to (a); never pretend a code was sent. Breaks while the
template is unapproved with Meta error 132000, already translated in
`notify.py`. Limits: a code proves control at that moment, not
business ownership; a shared family phone passes for the wrong
person; and each code is a template message, so the form needs the
onboard ping's one-per-day throttle.

## (c) Meta API lookup that the number is on WhatsApp

Proves nothing: the endpoint does not exist. Really it is (b)
without the code: send a template and treat acceptance as proof.
Less proof, same cost, same demo-mode failure. Named only so nobody
builds it expecting a clean boolean from Meta. The wa.me link already
built by `self_test_line` is the free manual version.

## (d) Match the number against the connected business number id

Proves the entered number is the one Meta registered for this WABA,
a different question from "is it hers". One read-only Graph call
(`GET /<PHONE_NUMBER_ID>`), no template, no new dependency. Breaks
without a token, and demo mode has none. Limit: the number id on
Aditya's Render service belongs to Aditya's demo or pilot WABA, not
to her shop, so matching would reject every legitimate new shop. It
belongs at WABA connection time, not onboarding. Do not build it
here.

## (e) Anything else genuinely shippable

- **wa.me self-check on the confirmation page.** One link, no token,
  no template, demo-safe. Proves existence to her eyes only.
- **Telegram as the verification channel.** No channel to the
  prospect, no handle collected. Not shippable.
- **SMS gateway, paid verification API, third party lookup.** Ruled
  out by the constraints.

## Recommendation

1. **Ship (e) now:** the wa.me link plus plain words that the number
   was checked for shape only. One link, zero cost, works in demo
   mode.
2. **Build (b) gated, not default:** it runs only when the sender is
   live and a code template is approved, and falls back to (a) plus
   the link when it cannot. Never block the
   download on a code in demo mode. File the code template alongside
   the owner ping template.
3. **Do not build (c) or (d).** (c) is (b) with less proof for the
   same cost; (d) answers a question no new shop can pass.

## What to pin in tests

- wa.me link carries the exact digits; the page says shape only.
- Code challenge: no sender means no code sent and the download still
  works; 132000 means "check unavailable"; wrong code refuses, right
  code passes; codes expire; one per day, mirroring `onboard_ping_due`.
- Hard rules: no dashes owner-facing, no phone number in the log,
  full suite green.
