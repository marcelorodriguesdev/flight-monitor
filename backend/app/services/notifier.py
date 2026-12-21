"""Canais de notificação: e-mail (SMTP) e Telegram. Configurados só via .env."""

from __future__ import annotations

import asyncio
import smtplib
from abc import ABC, abstractmethod
from email.message import EmailMessage

import httpx

from app.config import Settings, get_settings


class Notifier(ABC):
    channel: str

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    async def send(self, subject: str, body: str, html: str | None = None) -> None: ...


class EmailNotifier(Notifier):
    channel = "email"

    def __init__(self, settings: Settings | None = None) -> None:
        self.s = settings or get_settings()

    def is_configured(self) -> bool:
        return bool(self.s.smtp_host and self.s.smtp_from and self.s.smtp_to)

    def _send_sync(self, subject: str, body: str, html: str | None) -> None:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.s.smtp_from
        msg["To"] = self.s.smtp_to
        msg.set_content(body)
        if html:
            # Acentos viram entidades (&#243;): o HTML fica legível mesmo se o leitor ignorar o charset.
            ascii_html = html.encode("ascii", "xmlcharrefreplace").decode("ascii")
            msg.add_alternative(ascii_html, subtype="html")
        assert self.s.smtp_host
        with smtplib.SMTP(self.s.smtp_host, self.s.smtp_port, timeout=20) as smtp:
            if self.s.smtp_starttls:
                smtp.starttls()
            if self.s.smtp_user and self.s.smtp_password:
                smtp.login(self.s.smtp_user, self.s.smtp_password.get_secret_value())
            smtp.send_message(msg)

    async def send(self, subject: str, body: str, html: str | None = None) -> None:
        await asyncio.to_thread(self._send_sync, subject, body, html)


class TelegramNotifier(Notifier):
    channel = "telegram"

    def __init__(
        self, settings: Settings | None = None, client: httpx.AsyncClient | None = None
    ) -> None:
        self.s = settings or get_settings()
        self._client = client

    def is_configured(self) -> bool:
        return bool(self.s.telegram_bot_token and self.s.telegram_chat_id)

    async def send(self, subject: str, body: str, html: str | None = None) -> None:
        assert self.s.telegram_bot_token
        token = self.s.telegram_bot_token.get_secret_value()
        client = self._client or httpx.AsyncClient(timeout=15)
        try:
            resp = await client.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={
                    "chat_id": self.s.telegram_chat_id,
                    "text": f"{subject}\n\n{body}",
                    "disable_web_page_preview": True,
                },
            )
            resp.raise_for_status()
        finally:
            if self._client is None:
                await client.aclose()


def notifiers() -> dict[str, Notifier]:
    return {"email": EmailNotifier(), "telegram": TelegramNotifier()}
