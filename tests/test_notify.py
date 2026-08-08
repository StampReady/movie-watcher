import json

import pytest

from watcher.notify import NotifierError, build_notifier, webhook_payload
from watcher.report import Report

REPORT = Report(subject="Now available: Dune", body="Dune\n  Streaming: Netflix")


def test_no_channel_configured_is_an_error_not_a_silent_skip():
    with pytest.raises(NotifierError):
        build_notifier({})


def test_webhook_is_selected_when_its_url_is_present():
    notifier = build_notifier({"WEBHOOK_URL": "https://example.com/hook"})

    assert notifier.describe() == "webhook"


def test_smtp_is_selected_when_smtp_host_is_present():
    env = {
        "SMTP_HOST": "smtp.gmail.com",
        "SMTP_USER": "a@b.com",
        "SMTP_PASS": "pw",
        "NOTIFY_EMAIL": "me@example.com",
    }

    assert build_notifier(env).describe() == "smtp"


def test_webhook_wins_when_both_are_configured():
    """Webhook needs no app password, so prefer it when the user set one up."""
    env = {
        "WEBHOOK_URL": "https://example.com/hook",
        "SMTP_HOST": "smtp.gmail.com",
        "SMTP_USER": "a@b.com",
        "SMTP_PASS": "pw",
        "NOTIFY_EMAIL": "me@example.com",
    }

    assert build_notifier(env).describe() == "webhook"


def test_smtp_without_a_recipient_is_rejected_at_setup():
    env = {"SMTP_HOST": "smtp.gmail.com", "SMTP_USER": "a@b.com", "SMTP_PASS": "pw"}

    with pytest.raises(NotifierError) as exc:
        build_notifier(env)

    assert "NOTIFY_EMAIL" in str(exc.value)


def test_smtp_without_a_password_is_rejected_at_setup():
    env = {
        "SMTP_HOST": "smtp.gmail.com",
        "SMTP_USER": "a@b.com",
        "NOTIFY_EMAIL": "me@example.com",
    }

    with pytest.raises(NotifierError):
        build_notifier(env)


def test_discord_payload_uses_the_content_key():
    body, headers = webhook_payload("https://discord.com/api/webhooks/1/x", REPORT)

    assert json.loads(body)["content"].startswith("**Now available: Dune**")
    assert headers["Content-Type"] == "application/json"


def test_slack_payload_uses_the_text_key():
    body, _ = webhook_payload("https://hooks.slack.com/services/x", REPORT)

    assert "Dune" in json.loads(body)["text"]


def test_ntfy_receives_plain_text_with_the_subject_as_a_title_header():
    body, headers = webhook_payload("https://ntfy.sh/my-topic", REPORT)

    assert headers["Title"] == "Now available: Dune"
    assert body.decode("utf-8") == REPORT.body


def test_unknown_host_defaults_to_json_carrying_both_common_keys():
    """Maximizes the chance an arbitrary webhook renders something useful."""
    body, _ = webhook_payload("https://example.com/hook", REPORT)
    payload = json.loads(body)

    assert "Dune" in payload["text"]
    assert "Dune" in payload["content"]
