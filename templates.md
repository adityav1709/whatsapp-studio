# WhatsApp templates: filing pack

Two Meta WhatsApp templates are built in code but unfiled, so both
features stay silent until they are filed in WhatsApp Manager and
approved. There is no Meta account access from this repo and no
management token here, so filing through the API is not possible.
This file is the file ready spec: paste the bodies below into
WhatsApp Manager by hand, exactly as written.

Both templates: category UTILITY, language English (US), body only.
No header, no footer, no buttons. The code sends a single body
component, so a button would never be sent and a header parameter
would have nowhere to come from.

## Template 1: owner ping

Filed name: `owner_handoff_ping`

Used by: `whatsapp_studio/notify.py`, `WhatsAppNotifier.notify`.
Env vars: `OWNER_TEMPLATE_NAME`, `OWNER_TEMPLATE_LANGUAGE`
(default `en_US`).

Body to file:

```
A customer needs you at {{1}}
{{2}}
What they need: {{3}}
They said: {{4}}
Sent by your WhatsApp Studio receptionist.
```

Parameters, in order, exactly as the code sends them:

- `{{1}}` shop name, cut to 80 chars
- `{{2}}` customer name plus phone as `Name (phone)`, name cut to 60
- `{{3}}` reason for the handoff, cut to 120; when the reason is
  empty the code sends `asked for a person`
- `{{4}}` the customer's own words, cut to 200; when there is no
  message the code sends `no message left`

Example values for the Meta filing form:

- `{{1}}` Snips Salon
- `{{2}}` Priya Sharma (9811012345)
- `{{3}}` wants to move her appointment
- `{{4}}` Can I move my 4 pm haircut to 6 pm today please

Rendered:

```
A customer needs you at Snips Salon
Priya Sharma (9811012345)
What they need: wants to move her appointment
They said: Can I move my 4 pm haircut to 6 pm today please
Sent by your WhatsApp Studio receptionist.
```

Why the copy reads this way: the first line carries the whole news
for a busy owner mid customer. The name and number sit on their own
line so she can call straight from it. The message never says reply
here, because a reply would go to the Studio business number, not
to the customer. The last line names the sender because the message
arrives from the Studio number, a number she does not know. There
are no quote marks around the customer's words because the quote is
cut at 200 chars and can end mid sentence.

## Template 2: setup code

Filed name: `onboard_setup_code`

Used by: `whatsapp_studio/app.py`, `send_onboard_code`.
Env vars: `CODE_TEMPLATE_NAME`, `CODE_TEMPLATE_LANGUAGE`
(default `en_US`).

Body to file:

```
Your setup code for {{2}} is
{{1}}
Type it on the setup page to confirm your number. It works for 10 minutes.
Do not share this code with anyone.
```

Parameters, in order, exactly as the code sends them:

- `{{1}}` six digit code
- `{{2}}` shop name

Example values for the Meta filing form:

- `{{1}}` 482913
- `{{2}}` Snips Salon

Rendered:

```
Your setup code for Snips Salon is
482913
Type it on the setup page to confirm your number. It works for 10 minutes.
Do not share this code with anyone.
```

Why the copy reads this way: the shop name comes first as the trust
anchor, then the code alone on its own line so it is unmissable, then
one short line saying what it is for. Nothing in it reads like a
password reset.

If Meta rejects this template under UTILITY, refile the identical
body under AUTHENTICATION rather than rewriting the copy. Meta
sometimes pushes one time passcodes to AUTHENTICATION even when
filed as UTILITY. A rejection there is a category call, not a copy
problem.

## Filing steps in WhatsApp Manager

Do each template separately. Both are filed the same way.

1. Open Meta Business Suite, go to WhatsApp Manager, then Message
   Templates.
2. Create a template. Choose category UTILITY. Choose language
   English (US). Type the template name exactly as it will go in
   the env var: `owner_handoff_ping` for the ping,
   `onboard_setup_code` for the code.
3. Paste the body from above exactly, including the `{{n}}` slots
   in order. Do not add a header, a footer, or buttons.
4. When Meta asks for sample values for each parameter, enter the
   examples listed above.
5. Submit for review. Approval timing is Meta own; check status on
   the same Message Templates screen. Do not set any Render env var
   for a template until its status reads approved.
6. Repeat steps 2 to 5 for the second template.

## Render env vars to set after each approval

Set these only after the matching template shows approved in
WhatsApp Manager. Setting a name before approval does not help:
the code attempts sends and fails with Meta error 132000. The two
approvals are independent: set each template env vars as soon as
that template is approved, do not wait for the other one.

After the owner ping template is approved, set on Render:

1. `OWNER_WHATSAPP_NUMBER`: her personal WhatsApp number, digits
   only, for example `919999999998`. This must be her personal
   number, not the shop number. The code rejects it when it equals
   the shop number.
2. `OWNER_TEMPLATE_NAME`: the exact approved name, for example
   `owner_handoff_ping`.
3. `OWNER_TEMPLATE_LANGUAGE`: leave unset when the template is
   `en_US`, which is the code default. Set it to `en_US`
   explicitly if you want the value visible. Only set another
   value when the template was actually filed in another language.

After the setup code template is approved, set on Render:

1. `CODE_TEMPLATE_NAME`: the exact approved name, for example
   `onboard_setup_code`.
2. `CODE_TEMPLATE_LANGUAGE`: leave unset when the template is
   `en_US`, which is the code default.

Prerequisites that must already be set, or nothing sends at all:
`WHATSAPP_TOKEN` and `PHONE_NUMBER_ID`. Without both, the sender
is missing, the service is not live, and both features stay off
with no error. Also confirm demo mode is off on Render before
testing.

Copy the approved name from WhatsApp Manager into Render, do not
retype it from memory. Meta matches by exact name; a typo or a
case difference means every send fails. For the pilot, set only
the base vars, not the per shop overrides
(`OWNER_TEMPLATE_NAME_<SHOP>`, `CODE_TEMPLATE_NAME_<SHOP>`), which
win over the base vars when set.

## What still stays silent until approval

### Owner ping, until its template is approved

1. When `OWNER_TEMPLATE_NAME` is unset, the WhatsApp channel is
   never built. The notifier is Telegram only, or null when
   Telegram is also unset.
2. When the name is set but Meta has not approved the template,
   every ping attempt fails with Meta error 132000. The failure is
   logged and shown on the setup checklist in plain words as
   `template not approved by Meta yet`.
3. The failure never breaks the handoff and never blocks the
   customer confirmation. The handoff stays open on the dashboard,
   and the customer still gets their confirmation message.
4. Telegram fallback: when both channels are configured, the
   fanout notifier sends through each channel in turn, so a failed
   WhatsApp ping still reaches her on Telegram. When Telegram is
   not configured and WhatsApp fails, she hears nothing until
   approval lands.
5. No retry on WhatsApp. A failed ping is attempted once, at
   handoff open. The overnight summary and the still waiting nudge
   are Telegram only by design: the WhatsApp template carries one
   customer per message, so a catch up list cannot be sent through
   it.

### Setup code, until its template is approved

1. When `CODE_TEMPLATE_NAME` is unset, the code challenge is not
   ready and the confirmation page is exactly the pre code page.
   The step hides entirely.
2. When the name is set but Meta has not approved the template,
   the page offers the check, she taps to get a code, the send
   fails with Meta error 132000, and the page says so once and
   then hides the check.
3. That hidden flag lives in memory only. A server restart clears
   it, so after a restart the page offers the check again, she
   taps, and it fails with 132000 once more before hiding again.
   Minor wart, not a blocker: it only bites while the template is
   unapproved.
4. A failed send stores no code and counts against no cap. There
   is nothing for her to type back, and no resend timer starts.
5. Meta error 131026, message undeliverable, is a different case
   and stays as it is: the page reads it as `This number is not on
   WhatsApp`. That is about her number, not about template
   approval.

## Notes for the first live test

- Whether WhatsApp linkifies the number inside `{{2}}` depends on
  the digits as stored. Long press to copy works either way, but
  this needs a real phone test after filing. If it cannot be
  tapped, the fix is in how the phone is stored or formatted, not
  in the template.
- The code lives 10 minutes from send, not from receipt. If Meta
  delivery lags, she may receive a code with little life left. The
  page already offers a resend after a minute, capped at 5 per
  hour.
- Even with approved templates and correct env vars, no WhatsApp
  message goes out while demo mode is on, while the sender is
  missing, or while the live send switch is off. Filing alone
  enables nothing until the service is actually live.
