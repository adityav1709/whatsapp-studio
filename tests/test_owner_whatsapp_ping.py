"""Owner WhatsApp ping on handoff: a Meta template message to the
owner's personal number, Telegram kept as fallback through the
fan-out. No real network calls: a fake sender records the template
payload, and a fake HTTPError stands in for Meta's 132000 when the
template is not approved yet."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError, URLError

from test_live_send import FakeSender, make_profile
from test_llm import FixedLLM
from whatsapp_studio.app import Studio
from whatsapp_studio.bookings import IST
from whatsapp_studio.handoffs import HandoffStore
from whatsapp_studio.leads import LeadStore
from whatsapp_studio.notify import (
    FanoutNotifier,
    NullNotifier,
    TelegramNotifier,
    WhatsAppNotifier,
    notifier_from_env,
)

OWNER = "919876543210"
TEMPLATE = "owner_handoff_alert"


def template_error(code=132000):
    """A Meta error body as a real HTTPError would carry it."""
    body = json.dumps(
        {"error": {"code": code, "message": "Template does not exist"}}
    ).encode("utf-8")
    return HTTPError(
        "https://graph.facebook.com/v21.0/123/messages",
        400,
        "Bad Request",
        {},
        io.BytesIO(body),
    )


def http_error(status, code, message="Meta error"):
    """A Meta error body with a chosen HTTP status, fresh per call:
    a reused HTTPError reads an empty body the second time, so a
    test that reuses one instance misclassifies the retry."""
    body = json.dumps(
        {"error": {"code": code, "message": message}}
    ).encode("utf-8")
    return HTTPError(
        "https://graph.facebook.com/v21.0/123/messages",
        status,
        "Error",
        {},
        io.BytesIO(body),
    )


class FlakySender(FakeSender):
    """Fails send_template with each error in turn, then succeeds:
    one fresh error per attempt, the way Meta hands them out."""

    def __init__(self, errors):
        super().__init__()
        self._errors = list(errors)

    def send_template(self, to, template_name, language, parameters):
        self.template_calls.append((to, template_name, language, list(parameters)))
        if self._errors:
            raise self._errors.pop(0)
        return "wamid.template.{}".format(len(self.template_calls))


@contextlib.contextmanager
def studio_env(**overrides):
    """os.environ with every notifier var removed except the ones the
    test sets, so a test never inherits a real token from the shell."""
    env = dict(os.environ)
    for key in list(env):
        if key.startswith(("TELEGRAM_", "OWNER_", "WHATSAPP_")):
            del env[key]
    env.update(overrides)
    with mock.patch.dict(os.environ, env, clear=True):
        yield


def make_studio(tmp, sender=None, shop_id=None, demo_mode=False, dry_run=False):
    """A Studio with no explicit notifier, so the env fallback builds
    the real notifier from the patched environment."""
    return Studio(
        make_profile(),
        LeadStore(Path(tmp) / "leads.json"),
        handoffs=HandoffStore(),
        sender=sender,
        dry_run=dry_run,
        demo_mode=demo_mode,
        shop_id=shop_id,
        llm=FixedLLM("Facial is Rs 1499 for 60 minutes."),
    )


def checklist_item(items, label):
    for item_label, ok, hint in items:
        if item_label.startswith(label):
            return ok, hint
    return None, None


class RecordingNotifier:
    """Stand-in for a channel: records handoffs, never touches a network."""

    def __init__(self):
        self.calls = []

    def notify(self, business_name, handoff):
        self.calls.append((business_name, handoff))

    def notify_booking(self, business_name, booking):
        return None

    def notify_send_failed(self, business_name, entry):
        return None

    def notify_onboard(self, profile, seen_before=False):
        return None


class TemplatePayloadTest(unittest.TestCase):
    def test_template_payload_shape_and_truncation(self):
        sender = FakeSender()
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            OWNER_WHATSAPP_NUMBER=OWNER, OWNER_TEMPLATE_NAME=TEMPLATE
        ):
            studio = make_studio(tmp, sender=sender)
            self.assertIsInstance(studio.notifier, WhatsAppNotifier)
            trigger = "can I talk to a person please, this is urgent " * 10
            handoff = studio.handoffs.open(
                "919999999998", "Priya", "asked for a person", trigger
            )
            studio.notifier.notify("Glow & Grace Salon", handoff)
        self.assertEqual(
            sender.template_calls,
            [
                (
                    OWNER,
                    TEMPLATE,
                    "en_US",
                    [
                        "Glow & Grace Salon",
                        "Priya (919999999998)",
                        "asked for a person",
                        trigger[:200],
                    ],
                )
            ],
        )


    def test_empty_reason_and_trigger_fall_back_to_plain_words(self):
        sender = FakeSender()
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            OWNER_WHATSAPP_NUMBER=OWNER, OWNER_TEMPLATE_NAME=TEMPLATE
        ):
            studio = make_studio(tmp, sender=sender)
            handoff = studio.handoffs.open("919999999998", "Priya", "", "")
            studio.notifier.notify("Glow & Grace Salon", handoff)
        self.assertEqual(
            sender.template_calls,
            [
                (
                    OWNER,
                    TEMPLATE,
                    "en_US",
                    [
                        "Glow & Grace Salon",
                        "Priya (919999999998)",
                        "asked for a person",
                        "no message left",
                    ],
                )
            ],
        )


class UnapprovedTemplateTest(unittest.TestCase):
    def test_unapproved_template_swallowed_logged_and_handoff_stays_open(self):
        sender = FakeSender(fail_template_with=template_error())
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            OWNER_WHATSAPP_NUMBER=OWNER, OWNER_TEMPLATE_NAME=TEMPLATE
        ):
            studio = make_studio(tmp, sender=sender)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                # Open hours, pinned: without a now the ping is held
                # for opening once the shop has closed, and the
                # template error never fires.
                entry = studio.handle_non_text_message(
                    "919999999998", "audio", sender_name="Priya",
                    now=datetime(2026, 11, 15, 11, 0, tzinfo=IST),
                )
                for thread in studio._send_threads:
                    thread.join(timeout=5)
            lines = [line for line in buf.getvalue().splitlines() if line.strip()]
            self.assertEqual(len(lines), 1)
            self.assertIn("132000", lines[0])
            self.assertIn("owner whatsapp ping failed", lines[0])
            self.assertIsInstance(studio.notifier, WhatsAppNotifier)
            self.assertEqual(studio.notifier.last_failure["code"], 132000)
        # The handoff is real, the customer still got their
        # confirmation, and the ping was attempted once.
        self.assertIsNotNone(entry)
        self.assertIsNotNone(studio.handoffs.open_for("919999999998"))
        self.assertTrue(
            any(
                item.get("intent") == "handoff" and item.get("handoff")
                for item in studio.outbox
            )
        )
        self.assertEqual(len(sender.template_calls), 1)
        self.assertEqual(sender.template_calls[0][3][3], "sent a voice note")


def _retry_notifier(sender):
    return WhatsAppNotifier(sender, OWNER, TEMPLATE)


def _retry_handoff():
    return {"phone": "919999999998", "name": "Priya",
            "reason": "asked for a person", "trigger": "hello"}


class RetryTest(unittest.TestCase):
    def test_fast_500_then_success_retries_once_in_request(self):
        sender = FlakySender([http_error(500, 500, "Internal error")])
        notifier = _retry_notifier(sender)
        with mock.patch("time.sleep") as sleep:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                status = notifier.notify("Glow & Grace Salon", _retry_handoff())
        self.assertEqual(status, "sent")
        self.assertEqual(len(sender.template_calls), 2)
        self.assertEqual(notifier.last_attempts, 2)
        self.assertFalse(notifier.last_retryable)
        self.assertIsNone(notifier.last_failure)
        sleep.assert_called_once_with(1)

    def test_transport_error_then_success_retries_once_in_request(self):
        sender = FlakySender([URLError("connection refused")])
        notifier = _retry_notifier(sender)
        with mock.patch("time.sleep"):
            status = notifier.notify("Glow & Grace Salon", _retry_handoff())
        self.assertEqual(status, "sent")
        self.assertEqual(len(sender.template_calls), 2)
        self.assertIsNone(notifier.last_failure)

    def test_unapproved_template_never_retries(self):
        sender = FakeSender(fail_template_with=template_error())
        notifier = _retry_notifier(sender)
        with mock.patch("time.sleep") as sleep:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                status = notifier.notify("Glow & Grace Salon", _retry_handoff())
        self.assertEqual(status, "failed")
        self.assertEqual(len(sender.template_calls), 1)
        self.assertFalse(notifier.last_retryable)
        self.assertEqual(notifier.last_attempts, 1)
        self.assertEqual(notifier.last_failure["code"], 132000)
        self.assertIn("template not approved", notifier.failure_note())
        sleep.assert_not_called()

    def test_401_never_retries(self):
        sender = FlakySender([http_error(401, 190, "Bad token")])
        notifier = _retry_notifier(sender)
        with mock.patch("time.sleep") as sleep:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                status = notifier.notify("Glow & Grace Salon", _retry_handoff())
        self.assertEqual(status, "failed")
        self.assertEqual(len(sender.template_calls), 1)
        self.assertFalse(notifier.last_retryable)
        sleep.assert_not_called()

    def test_131026_never_retries(self):
        sender = FakeSender(fail_template_with=template_error(131026))
        notifier = _retry_notifier(sender)
        with mock.patch("time.sleep") as sleep:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                status = notifier.notify("Glow & Grace Salon", _retry_handoff())
        self.assertEqual(status, "failed")
        self.assertEqual(len(sender.template_calls), 1)
        self.assertFalse(notifier.last_retryable)
        self.assertIn("could not be delivered", notifier.failure_note())
        sleep.assert_not_called()

    def test_timeout_never_retries_in_request_but_is_retryable(self):
        sender = FlakySender([TimeoutError("timed out")])
        notifier = _retry_notifier(sender)
        with mock.patch("time.sleep") as sleep:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                status = notifier.notify("Glow & Grace Salon", _retry_handoff())
        self.assertEqual(status, "failed")
        self.assertEqual(len(sender.template_calls), 1)
        self.assertTrue(notifier.last_retryable)
        self.assertEqual(notifier.last_attempts, 1)
        sleep.assert_not_called()

    def test_429_never_retries_in_request_but_is_retryable(self):
        sender = FlakySender([http_error(429, 4, "Rate limited")])
        notifier = _retry_notifier(sender)
        with mock.patch("time.sleep") as sleep:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                status = notifier.notify("Glow & Grace Salon", _retry_handoff())
        self.assertEqual(status, "failed")
        self.assertEqual(len(sender.template_calls), 1)
        self.assertTrue(notifier.last_retryable)
        sleep.assert_not_called()

    def test_slow_500_goes_to_the_queue_not_an_in_request_retry(self):
        sender = FlakySender([http_error(500, 500, "Internal error")])
        notifier = _retry_notifier(sender)
        with mock.patch("time.sleep") as sleep, mock.patch(
            "time.monotonic", side_effect=[0.0, 9.5]
        ):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                status = notifier.notify("Glow & Grace Salon", _retry_handoff())
        self.assertEqual(status, "failed")
        self.assertEqual(len(sender.template_calls), 1)
        self.assertTrue(notifier.last_retryable)
        sleep.assert_not_called()

    def test_200_without_message_id_never_retries(self):
        sender = FlakySender(
            [ValueError("Meta send succeeded but returned no message id")]
        )
        notifier = _retry_notifier(sender)
        with mock.patch("time.sleep") as sleep:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                status = notifier.notify("Glow & Grace Salon", _retry_handoff())
        self.assertEqual(status, "failed")
        self.assertEqual(len(sender.template_calls), 1)
        self.assertFalse(notifier.last_retryable)
        sleep.assert_not_called()

    def test_success_after_an_earlier_failure_clears_the_failure(self):
        sender = FlakySender([
            http_error(500, 500, "Internal error"),
            http_error(500, 500, "Internal error"),
        ])
        notifier = _retry_notifier(sender)
        with mock.patch("time.sleep"):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                status = notifier.notify("Glow & Grace Salon", _retry_handoff())
        self.assertEqual(status, "failed")
        self.assertIsNotNone(notifier.last_failure)
        with mock.patch("time.sleep"):
            status = notifier.notify("Glow & Grace Salon", _retry_handoff())
        self.assertEqual(status, "sent")
        self.assertEqual(len(sender.template_calls), 3)
        self.assertIsNone(notifier.last_failure)
        self.assertIsNone(notifier.failure_note())

    def test_sweep_attempt_is_a_single_send(self):
        sender = FlakySender([http_error(500, 500, "Internal error")])
        notifier = _retry_notifier(sender)
        with mock.patch("time.sleep") as sleep:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                status = notifier.notify(
                    "Glow & Grace Salon", _retry_handoff(),
                    retry_in_request=False,
                )
        self.assertEqual(status, "failed")
        self.assertEqual(len(sender.template_calls), 1)
        self.assertTrue(notifier.last_retryable)
        sleep.assert_not_called()


class FanoutTest(unittest.TestCase):
    def test_both_channels_receive_the_handoff(self):
        telegram = RecordingNotifier()
        sender = FakeSender()
        whatsapp = WhatsAppNotifier(sender, OWNER, TEMPLATE)
        fanout = FanoutNotifier([telegram, whatsapp])
        handoff = {"phone": "919999999998", "name": "Priya",
                   "reason": "asked for a person", "trigger": "hello"}
        fanout.notify("Glow & Grace Salon", handoff)
        self.assertEqual(len(telegram.calls), 1)
        self.assertEqual(telegram.calls[0][1], handoff)
        self.assertEqual(len(sender.template_calls), 1)

    def test_whatsapp_failure_does_not_stop_telegram(self):
        telegram = RecordingNotifier()
        sender = FakeSender(fail_template_with=template_error())
        whatsapp = WhatsAppNotifier(sender, OWNER, TEMPLATE)
        fanout = FanoutNotifier([telegram, whatsapp])
        handoff = {"phone": "919999999998", "name": "Priya",
                   "reason": "asked for a person", "trigger": "hello"}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            fanout.notify("Glow & Grace Salon", handoff)
        self.assertEqual(len(telegram.calls), 1)
        self.assertEqual(len(sender.template_calls), 1)
        self.assertIn("132000", buf.getvalue())

    def test_env_builds_fanout_when_both_channels_are_configured(self):
        with studio_env(
            TELEGRAM_BOT_TOKEN="token",
            TELEGRAM_CHAT_ID="123",
            OWNER_WHATSAPP_NUMBER=OWNER,
            OWNER_TEMPLATE_NAME=TEMPLATE,
        ):
            notifier = notifier_from_env(sender=FakeSender())
        self.assertIsInstance(notifier, FanoutNotifier)
        self.assertTrue(
            any(isinstance(n, TelegramNotifier) for n in notifier.notifiers)
        )
        self.assertTrue(
            any(isinstance(n, WhatsAppNotifier) for n in notifier.notifiers)
        )


class PerShopRoutingTest(unittest.TestCase):
    def test_each_shop_pings_only_its_own_owner(self):
        glow_sender = FakeSender()
        snips_sender = FakeSender()
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            OWNER_WHATSAPP_NUMBER="913333333333",
            OWNER_WHATSAPP_NUMBER_GLOW="911111111111",
            OWNER_WHATSAPP_NUMBER_SNIPS="912222222222",
            OWNER_TEMPLATE_NAME=TEMPLATE,
        ):
            glow = make_studio(tmp, sender=glow_sender, shop_id="glow")
            snips = make_studio(tmp, sender=snips_sender, shop_id="snips")
            glow_handoff = glow.handoffs.open(
                "919999999998", "Priya", "asked for a person", "hello"
            )
            snips_handoff = snips.handoffs.open(
                "919999999997", "Rahul", "asked for a person", "hello"
            )
            glow.notifier.notify("Glow & Grace Salon", glow_handoff)
            snips.notifier.notify("Glow & Grace Salon", snips_handoff)
        self.assertEqual(
            [call[0] for call in glow_sender.template_calls], ["911111111111"]
        )
        self.assertEqual(
            [call[0] for call in snips_sender.template_calls], ["912222222222"]
        )


class NoSendTest(unittest.TestCase):
    def test_no_whatsapp_channel_in_demo_mode(self):
        sender = FakeSender()
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            OWNER_WHATSAPP_NUMBER=OWNER, OWNER_TEMPLATE_NAME=TEMPLATE
        ):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                studio = make_studio(tmp, sender=sender, demo_mode=True)
            self.assertIsInstance(studio.notifier, NullNotifier)
            studio.handle_non_text_message(
                "919999999998", "audio", sender_name="Priya"
            )
        self.assertEqual(sender.template_calls, [])

    def test_dry_run_logs_instead_of_sending(self):
        sender = FakeSender()
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            OWNER_WHATSAPP_NUMBER=OWNER, OWNER_TEMPLATE_NAME=TEMPLATE
        ):
            studio = make_studio(tmp, sender=sender, dry_run=True)
            self.assertIsInstance(studio.notifier, WhatsAppNotifier)
            handoff = studio.handoffs.open(
                "919999999998", "Priya", "asked for a person", "hello"
            )
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                studio.notifier.notify("Glow & Grace Salon", handoff)
        self.assertEqual(sender.template_calls, [])
        self.assertIn("sending is off", buf.getvalue())

    def test_kill_switch_logs_instead_of_sending(self):
        sender = FakeSender()
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            OWNER_WHATSAPP_NUMBER=OWNER, OWNER_TEMPLATE_NAME=TEMPLATE
        ):
            studio = make_studio(tmp, sender=sender)
            studio.disable_sending()
            handoff = studio.handoffs.open(
                "919999999998", "Priya", "asked for a person", "hello"
            )
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                studio.notifier.notify("Glow & Grace Salon", handoff)
        self.assertEqual(sender.template_calls, [])
        self.assertIn("sending is off", buf.getvalue())


class OffByDefaultTest(unittest.TestCase):
    def test_no_owner_vars_means_no_whatsapp_channel(self):
        with tempfile.TemporaryDirectory() as tmp, studio_env():
            studio = make_studio(tmp, sender=FakeSender())
            self.assertIsInstance(studio.notifier, NullNotifier)
            items = studio.setup_checklist()
            ok, _hint = checklist_item(items, "Owner alerts on")
            self.assertFalse(ok)
            self.assertIsNone(checklist_item(items, "Owner WhatsApp ping")[0])

    def test_telegram_alone_still_works_and_hides_the_whatsapp_line(self):
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            TELEGRAM_BOT_TOKEN="token", TELEGRAM_CHAT_ID="123"
        ):
            studio = make_studio(tmp, sender=FakeSender())
            self.assertIsInstance(studio.notifier, TelegramNotifier)
            items = studio.setup_checklist()
            ok, _hint = checklist_item(items, "Owner alerts on")
            self.assertTrue(ok)
            self.assertIsNone(checklist_item(items, "Owner WhatsApp ping")[0])


class SelfSendTest(unittest.TestCase):
    def test_owner_number_equal_to_shop_number_builds_no_channel(self):
        # make_profile's phone is 919999999999: the shop's own number.
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            OWNER_WHATSAPP_NUMBER="919999999999", OWNER_TEMPLATE_NAME=TEMPLATE
        ):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                studio = make_studio(tmp, sender=FakeSender())
            self.assertIsInstance(studio.notifier, NullNotifier)
            self.assertIn("owner whatsapp ping off", buf.getvalue())
            _ok, hint = checklist_item(
                studio.setup_checklist(), "Owner WhatsApp ping"
            )
            self.assertFalse(_ok)
            self.assertIn("own number", hint)


class InvalidNumberTest(unittest.TestCase):
    def test_invalid_number_logs_once_and_builds_no_channel(self):
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            OWNER_WHATSAPP_NUMBER="not-a-number", OWNER_TEMPLATE_NAME=TEMPLATE
        ):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                studio = make_studio(tmp, sender=FakeSender())
            self.assertIsInstance(studio.notifier, NullNotifier)
            self.assertEqual(len(buf.getvalue().splitlines()), 1)
            self.assertIn("owner whatsapp ping off", buf.getvalue())
            _ok, hint = checklist_item(
                studio.setup_checklist(), "Owner WhatsApp ping"
            )
            self.assertFalse(_ok)
            self.assertIn("not a valid", hint)


class ChecklistTest(unittest.TestCase):
    def test_whatsapp_only(self):
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            OWNER_WHATSAPP_NUMBER=OWNER, OWNER_TEMPLATE_NAME=TEMPLATE
        ):
            studio = make_studio(tmp, sender=FakeSender())
            items = studio.setup_checklist()
        ok, _hint = checklist_item(items, "Owner alerts on")
        self.assertTrue(ok)
        ok, _hint = checklist_item(items, "Owner WhatsApp ping to " + OWNER)
        self.assertTrue(ok)

    def test_both_channels(self):
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            TELEGRAM_BOT_TOKEN="token",
            TELEGRAM_CHAT_ID="123",
            OWNER_WHATSAPP_NUMBER=OWNER,
            OWNER_TEMPLATE_NAME=TEMPLATE,
        ):
            studio = make_studio(tmp, sender=FakeSender())
            items = studio.setup_checklist()
        ok, _hint = checklist_item(items, "Owner alerts on")
        self.assertTrue(ok)
        ok, _hint = checklist_item(items, "Owner WhatsApp ping to " + OWNER)
        self.assertTrue(ok)

    def test_whatsapp_configured_but_no_sender(self):
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            OWNER_WHATSAPP_NUMBER=OWNER, OWNER_TEMPLATE_NAME=TEMPLATE
        ):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                studio = make_studio(tmp, sender=None)
            items = studio.setup_checklist()
        ok, hint = checklist_item(items, "Owner WhatsApp ping")
        self.assertFalse(ok)
        self.assertIn("WHATSAPP_TOKEN", hint)

    def test_last_failure_reported_on_the_checklist(self):
        sender = FakeSender(fail_template_with=template_error())
        with tempfile.TemporaryDirectory() as tmp, studio_env(
            OWNER_WHATSAPP_NUMBER=OWNER, OWNER_TEMPLATE_NAME=TEMPLATE
        ):
            studio = make_studio(tmp, sender=sender)
            handoff = studio.handoffs.open(
                "919999999998", "Priya", "asked for a person", "hello"
            )
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                studio.notifier.notify("Glow & Grace Salon", handoff)
            items = studio.setup_checklist()
        ok, hint = checklist_item(items, "Owner WhatsApp ping")
        self.assertFalse(ok)
        self.assertIn("template not approved", hint)


if __name__ == "__main__":
    unittest.main()
