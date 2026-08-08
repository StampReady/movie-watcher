"""Delivery channels.

Email is the obvious channel and the one people abandon setup over: Gmail
requires 2FA plus an app password before SMTP works at all. A webhook is one
pasted URL, so it is offered alongside and preferred when both are present.
"""

import json
import smtplib
import ssl
import urllib.error
import urllib.parse
import urllib.request
from email.message import EmailMessage


class NotifierError(Exception):
    """No usable delivery channel, or delivery failed."""


def build_notifier(env):
    """Pick a channel from the environment, or raise if none is usable."""
    webhook_url = (env.get("WEBHOOK_URL") or "").strip()
    if webhook_url:
        return _WebhookNotifier(webhook_url)

    if (env.get("SMTP_HOST") or "").strip():
        return _SMTPNotifier(env)

    raise NotifierError(
        "No delivery channel configured. Set WEBHOOK_URL (easiest) or "
        "SMTP_HOST + SMTP_USER + SMTP_PASS + NOTIFY_EMAIL."
    )


def webhook_payload(url, report):
    """Shape the request body for the webhook host. Returns (body, headers).

    Discord, Slack and ntfy each expect a different shape; guessing from the
    host means the user only ever has to paste a URL.
    """
    host = (urllib.parse.urlparse(url).hostname or "").lower()

    if "discord" in host:
        text = f"**{report.subject}**\n{report.body}"
        return json.dumps({"content": text}).encode("utf-8"), {
            "Content-Type": "application/json"
        }

    if "slack" in host:
        text = f"*{report.subject}*\n{report.body}"
        return json.dumps({"text": text}).encode("utf-8"), {
            "Content-Type": "application/json"
        }

    if "ntfy" in host:
        return report.body.encode("utf-8"), {
            "Content-Type": "text/plain; charset=utf-8",
            "Title": report.subject,
        }

    # Unknown endpoint: send both common keys. Receivers ignore extra fields.
    text = f"{report.subject}\n\n{report.body}"
    return json.dumps({"text": text, "content": text}).encode("utf-8"), {
        "Content-Type": "application/json"
    }


class _WebhookNotifier:
    def __init__(self, url):
        self.url = url

    def describe(self):
        return "webhook"

    def send(self, report):
        body, headers = webhook_payload(self.url, report)
        request = urllib.request.Request(
            self.url, data=body, headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                if response.status >= 400:
                    raise NotifierError(f"Webhook returned HTTP {response.status}")
        except urllib.error.HTTPError as exc:
            raise NotifierError(f"Webhook returned HTTP {exc.code}") from None
        except (urllib.error.URLError, TimeoutError) as exc:
            raise NotifierError(f"Could not reach the webhook: {exc}") from None


class _SMTPNotifier:
    def __init__(self, env):
        self.host = (env.get("SMTP_HOST") or "").strip()
        self.port = int(env.get("SMTP_PORT") or 587)
        self.user = (env.get("SMTP_USER") or "").strip()
        self.password = env.get("SMTP_PASS") or ""
        self.recipient = (env.get("NOTIFY_EMAIL") or "").strip()

        # Validate at construction so a broken config fails before the run
        # does work, not after.
        missing = [
            name
            for name, value in (
                ("SMTP_USER", self.user),
                ("SMTP_PASS", self.password),
                ("NOTIFY_EMAIL", self.recipient),
            )
            if not value
        ]
        if missing:
            raise NotifierError(f"SMTP is configured but {', '.join(missing)} is unset")

    def describe(self):
        return "smtp"

    def send(self, report):
        message = EmailMessage()
        message["Subject"] = report.subject
        message["From"] = self.user
        message["To"] = self.recipient
        message.set_content(report.body)

        try:
            if self.port == 465:
                with smtplib.SMTP_SSL(
                    self.host, self.port, timeout=30, context=ssl.create_default_context()
                ) as server:
                    server.login(self.user, self.password)
                    server.send_message(message)
            else:
                with smtplib.SMTP(self.host, self.port, timeout=30) as server:
                    server.starttls(context=ssl.create_default_context())
                    server.login(self.user, self.password)
                    server.send_message(message)
        except smtplib.SMTPAuthenticationError:
            raise NotifierError(
                "SMTP login was rejected. For Gmail you must enable 2-Step "
                "Verification and use a 16-character App Password, not your "
                "account password."
            ) from None
        except (smtplib.SMTPException, OSError) as exc:
            raise NotifierError(f"Could not send email: {exc}") from None
