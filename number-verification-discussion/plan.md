# Number verification at setup — plan

Session 31, Sat Nov 28 2026. The gap: /onboard accepts any 10 digit
Indian mobile that passes the shape check, including a typo typed
twice and someone else's number. Nothing checks the number is a real
WhatsApp number, or that the typer controls it. Three briefs in this
folder (owner, customer experience, engineering). This plan is the
synthesis; where the briefs disagree, the deciding voice is named.

## The slice to build this run

Ship the check that costs nothing and cannot lock anyone out, and
make the human proof the owner already trusts do the real verifying.

1. The confirmation page shows her number back big and clear, with
   the plain question "Is this the number your customers already
   message?" and a "Change it" link back to the form with everything
   she typed kept.
2. The confirmation page carries a wa.me link for her number, built
   from the existing `self_test_line`, so she can tap it and see the
   number open in WhatsApp with her own eyes.
3. The page says honestly, in plain words, that the number was
   checked for shape only, and that the real check is Aditya
   messaging her on WhatsApp to switch it on. That message is the
   verification: she replies yes, and only then does anything go
   live. Nothing is gated on a code this run.
4. The code challenge (option b) is NOT built this run. It is filed
   as the next slice, gated, and it never blocks the download.

## Where the briefs disagreed, and the call

- A WhatsApp code step before the confirmation page and the download
  (CX brief, with exact copy for the code step and six failure
  messages): rejected for this run. The owner brief vetoes it in
  plain terms: never ask her to fetch a code from WhatsApp while
  filling the web form on the same phone. She is on her feet between
  customers with one hand free, and a code that pulls her out of the
  page, expires, or never arrives is the thing that makes her abandon
  the form and never come back. The owner brief wins here, because
  the form that loses her loses the shop. CX's code step copy and
  failure messages are kept in this plan, verbatim, as the copy for
  the future gated build, not as copy for this run.
- Aditya sends the code by hand when he gets the signup ping (CX
  brief's open question) vs automatic sending from the Studio number
  (engineering brief): neither, this run. The deciding voice is the
  owner: what she trusts is a person, not a code. Aditya messaging
  her on the number she gave, using her shop name, and asking her to
  reply yes is proof enough for her, and the confirmation page
  already promises exactly that message. So the switch on message
  becomes the verification moment, and her yes is the proof. The
  code question is parked until the gated build.
- Meta API lookup that the number is on WhatsApp (option c): does
  not exist. Engineering verified the old on premise /contacts
  endpoint sunset in October 2025, so there is no clean boolean to
  call. All three briefs agree; do not build it. The wa.me link is
  the free manual version of it.
- Matching the number against the connected business number id
  (option d): rejected. The number id on Aditya's Render service
  belongs to his demo or pilot WABA, not to her shop, so matching
  would reject every legitimate new shop. It belongs at WABA
  connection time, not onboarding.
- The landline failure line (CX copy: "This looks like a landline
  number. WhatsApp needs a mobile number. Please use your mobile
  number."): kept only for the future gated build, and only if a
  failed send proves it. The shape check cannot tell a landline from
  a mobile; most landlines fail the first digit check by luck, not by
  design. Nothing this run claims to detect a landline.

## The exact owner-facing copy (this run)

Form, under Your WhatsApp number (replaces the current helper text,
which warns without checking):

> Use the number your customers already message on WhatsApp. We
> check the shape of the number here. Aditya will message you on
> this number to switch it on, so check it reads right. Only Aditya
> sees this number.

Form, under Type it again (unchanged, CX brief keeps it):

> Type the same number again. If the two do not match, we will ask
> you to check them.

Confirmation page, number shown back big, then:

> Is this the number your customers already message?
>
> Tap the link to open it in WhatsApp and check it is yours. If it
> is wrong, tap Change it and fix it before you send the file.
>
> We checked the shape of this number only. Aditya will message you
> on WhatsApp using your shop name. When he does, reply yes, and
> nothing goes live until you say so.

The "Change it" link goes back to /onboard with every field she
typed kept, the same round trip the form already does on an error.

The two existing shape errors are kept as is; they already read well.

## Mechanism (engineering brief)

- All of this run lives in `app.py`: `_onboard_confirmation_html`
  gains the number shown back, the wa.me link, and the honest shape
  only line. The wa.me link reuses `self_test_line`, which already
  builds it from the digits. No new endpoint, no new storage, no new
  dependency, no token, no template. Works in demo mode.
- The "Change it" link is a plain link to /onboard. The form already
  keeps entered values on an error round trip; the link reuses that
  behaviour so she never retypes her services and prices.
- Nothing is stored and nothing is logged with the number in it. The
  one ping per number per day rule (`onboard_ping_due`) is untouched.
- The switch on message as verification is a process step, not code:
  when Aditya messages her, he uses her shop name and asks her to
  reply yes. If she says the number is wrong, he asks her to fix it
  on the form and send the file again. The confirmation page already
  promises he will message her; this run makes that promise carry the
  weight of the check.

## Copy kept for the future gated code build (not this run)

CX brief verbatim, for when the sender is live and a code template is
approved. The code step never blocks the download in demo mode, and
it never runs without a token.

Code step:

> Check your WhatsApp
>
> We sent a code to 98991 27791 on WhatsApp. Type the code here to
> show this number is yours.
>
> Your code
>
> Confirm my number
>
> No code yet? Wait a minute, then tap Send the code again.

Failure messages:

> That code does not match. Check the message on WhatsApp and try
> again.

> That code has run out. Tap Send the code again for a new one.

> Too many wrong tries. Wait 10 minutes, then tap Send the code
> again.

> No code yet? Check the number above. If it is right, tap Send the
> code again. If it is wrong, change it and start again.

> This number is not on WhatsApp. Use the number your customers
> message, or set up WhatsApp on it first.

Human way out, under the code box:

> Stuck? Aditya will message you on WhatsApp and check it with you.
> Nothing goes live until you say so.

After the code checks out:

> Your number is checked. Aditya will message you on WhatsApp. When
> he does, send him this file.

Gating rules for that build, from the engineering brief: the code
challenge runs only when the sender is live and a code template is
approved; without a token or an approved template it falls back to
this run's slice and never pretends a code was sent. The code is a
stdlib `secrets` value held in memory with an expiry, sent by
template through `send.py::send_template`, mirroring the onboard
ping's one per day throttle. Meta error 132000 (template unapproved)
means "check unavailable", already translated in `notify.py`. File
the code template alongside the owner ping template, which is still
awaiting Meta approval.

## Copy rules

- No dashes of any kind in any owner-facing line (repo hard rule).
  Every line above was written dash free; tests pin them verbatim
  and pin the no dash rule on the rendered confirmation page.
- The old helper text under Your WhatsApp number is retired; the new
  line replaces it.

## Tests (in `tests/test_onboard.py`, adapting the engineering brief)

- Confirmation page shows the exact digits she typed, big and clear,
  with the "Is this the number your customers already message?"
  question and a Change it link back to /onboard.
- The wa.me link carries the exact digits and opens the number she
  typed, not a normalised guess.
- The page says the number was checked for shape only, and that
  Aditya will message her and nothing goes live until she says so.
- Change it returns to the form with every field kept, including
  services and prices.
- The new form helper line is pinned verbatim; the two shape errors
  are unchanged.
- No dash of any kind appears in any rendered owner-facing line on
  the form or the confirmation page.
- No phone number appears in any log line.

## Rollout

Local commit, full suite green, live HTTP smoke test in a scratch
copy, push (connector first, browser web route on the usual service
restart failure), verify remote blobs, live Render check. File the
code template alongside the owner ping template so the gated build is
ready when Meta approves.
