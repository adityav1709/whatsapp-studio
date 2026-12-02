# Number verification: customer experience brief

I sign the shop up. One gap: the form trusts the phone number she types, and nothing ever checks it.

## What is true today

From `app.py` and `config.py`, the form asks for her WhatsApp number twice, `phone` and `phone_confirm`. Validation only checks shape: strip spaces and +91, then 10 digits starting 6 to 9, with the two entries matching. The form warns her that a wrong number means her receptionist answers from nowhere. A warning is not a check. On success she downloads a shop file with that number. If it is wrong, the ping, the file, and the switch on message go to the wrong place.

## Failure modes, and what each one costs

**A typo that still looks right.** Two digits swapped can still pass the 10 digit check. Aditya messages a stranger, the real owner waits, and we lose the shop.

**Someone else's number.** A staff member's, a family member's, or one she no longer controls. Shop messages and customer names go to someone who never agreed. Cost: a privacy problem and a rebuild.

**A number with no WhatsApp.** A valid SIM with no WhatsApp passes the shape check. All looks fine until switch on, when nothing can answer. Cost: the setup work is done before anyone finds out.

**A landline.** Most landlines fail the first digit check by luck, not by design. The check cannot tell a landline from a mobile. Cost: the same silent shop, found even later.

**A number that never answers the code.** The phone is off, there is no signal, or she does not check WhatsApp. Today this is invisible: a half signed up shop, unless the code step has a resend and a human way out.

## Recommendation

Send a short code to the number she typed, on WhatsApp, and ask her to type it back, before the confirmation page and the download, because the file carries the number. The code travels on WhatsApp using sending the product already has, so no new service and no new cost. Open question: the shop is not live yet at signup, so the code cannot come from her own shop number. Simplest is Aditya sending it by hand when he gets the signup ping. Slow and manual, so weigh it against sending it automatically from the Studio number.

## Exact copy

Form, under Your WhatsApp number:

> Use the number your customers already message on WhatsApp. We will send a short code to this number, so we know it is yours. Only Aditya sees this number.

Form, under Type it again:

> Type the same number again. If the two do not match, we will ask you to check them.

Keep the two shape errors: "That does not look like an Indian mobile number. It should be 10 digits, like 98991 27791." and "The two numbers do not match. Type the same number twice."

Code step:

> Check your WhatsApp
>
> We sent a code to 98991 27791 on WhatsApp. Type the code here to show this number is yours.
>
> Your code
>
> Confirm my number
>
> No code yet? Wait a minute, then tap Send the code again.

Failure messages:

> That code does not match. Check the message on WhatsApp and try again.

> That code has run out. Tap Send the code again for a new one.

> Too many wrong tries. Wait 10 minutes, then tap Send the code again.

> No code yet? Check the number above. If it is right, tap Send the code again. If it is wrong, change it and start again.

> This number is not on WhatsApp. Use the number your customers message, or set up WhatsApp on it first.

> This looks like a landline number. WhatsApp needs a mobile number. Please use your mobile number.

Human way out, under the code box:

> Stuck? Aditya will message you on WhatsApp and check it with you. Nothing goes live until you say so.

After the code checks out, the confirmation page says:

> Your number is checked. Aditya will message you on WhatsApp. When he does, send him this file.
