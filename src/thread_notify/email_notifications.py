from __future__ import annotations

import os
import sys
import threading
import traceback
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from smtplib import SMTP, SMTP_SSL
from typing import Callable

DEFAULT_THREAD_NOTIFY_RECIPIENTS = ("wtxqwhw1234@163.com",)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class EmailConfig:
    smtp_host: str
    smtp_port: int
    username: str | None
    password: str | None
    from_addr: str
    to_addrs: tuple[str, ...]
    use_tls: bool = True
    use_ssl: bool = False
    timeout_seconds: float = 30.0
    subject_prefix: str = "[thread-notify]"

    @classmethod
    def from_env(cls, prefix: str = "THREAD_NOTIFY_") -> "EmailConfig":
        smtp_host = os.environ[f"{prefix}SMTP_HOST"]
        smtp_port = int(os.environ.get(f"{prefix}SMTP_PORT", "587"))
        username = os.environ.get(f"{prefix}SMTP_USERNAME")
        password = os.environ.get(f"{prefix}SMTP_PASSWORD")
        from_addr = os.environ[f"{prefix}FROM"]
        raw_to = os.environ.get(f"{prefix}TO")
        to_addrs = _parse_recipients(raw_to)
        if not to_addrs:
            raise ValueError(f"{prefix}TO must contain at least one recipient")
        use_tls = _parse_bool(os.environ.get(f"{prefix}USE_TLS", "true"))
        use_ssl = _parse_bool(os.environ.get(f"{prefix}USE_SSL", "false"))
        timeout_seconds = float(os.environ.get(f"{prefix}TIMEOUT_SECONDS", "30"))
        subject_prefix = os.environ.get(f"{prefix}SUBJECT_PREFIX", "[thread-notify]")
        return cls(
            smtp_host=smtp_host,
            smtp_port=smtp_port,
            username=username,
            password=password,
            from_addr=from_addr,
            to_addrs=to_addrs,
            use_tls=use_tls,
            use_ssl=use_ssl,
            timeout_seconds=timeout_seconds,
            subject_prefix=subject_prefix,
        )


def _parse_recipients(raw_to: str | None) -> tuple[str, ...]:
    if not raw_to or not raw_to.strip():
        return DEFAULT_THREAD_NOTIFY_RECIPIENTS
    return tuple(
        addr.strip()
        for chunk in raw_to.split(";")
        for addr in chunk.split(",")
        if addr.strip()
    )


DeliveryFunc = Callable[[EmailMessage, EmailConfig], None]


class EmailNotifier:
    def __init__(
        self,
        config: EmailConfig,
        delivery_func: DeliveryFunc | None = None,
    ) -> None:
        self.config = config
        self._delivery_func = delivery_func or self._deliver_via_smtp

    def send_thread_stopped(
        self,
        *,
        thread_name: str,
        started_at: datetime,
        finished_at: datetime,
        error: BaseException | None = None,
        traceback_text: str | None = None,
    ) -> None:
        status = "FAILED" if error else "STOPPED"
        duration_seconds = max((finished_at - started_at).total_seconds(), 0.0)
        message = EmailMessage()
        message["Subject"] = f"{self.config.subject_prefix} {status}: {thread_name}"
        message["From"] = self.config.from_addr
        message["To"] = ", ".join(self.config.to_addrs)
        message.set_content(
            self._build_body(
                thread_name=thread_name,
                started_at=started_at,
                finished_at=finished_at,
                duration_seconds=duration_seconds,
                error=error,
                traceback_text=traceback_text,
            )
        )
        self._delivery_func(message, self.config)

    @staticmethod
    def _build_body(
        *,
        thread_name: str,
        started_at: datetime,
        finished_at: datetime,
        duration_seconds: float,
        error: BaseException | None,
        traceback_text: str | None,
    ) -> str:
        lines = [
            f"thread_name: {thread_name}",
            f"status: {'failed' if error else 'stopped'}",
            f"started_at_utc: {started_at.isoformat()}",
            f"finished_at_utc: {finished_at.isoformat()}",
            f"duration_seconds: {duration_seconds:.3f}",
        ]
        if error is not None:
            lines.append(f"error_type: {error.__class__.__name__}")
            lines.append(f"error_message: {error}")
            if traceback_text:
                lines.extend(["", "traceback:", traceback_text.rstrip()])
        return "\n".join(lines) + "\n"

    @staticmethod
    def _deliver_via_smtp(message: EmailMessage, config: EmailConfig) -> None:
        smtp_cls = SMTP_SSL if config.use_ssl else SMTP
        with smtp_cls(
            config.smtp_host,
            config.smtp_port,
            timeout=config.timeout_seconds,
        ) as client:
            if config.use_tls and not config.use_ssl:
                client.starttls()
            if config.username:
                client.login(config.username, config.password or "")
            client.send_message(message)


def install_thread_stop_email_notifications(
    notifier: EmailNotifier,
) -> Callable[[], None]:
    original_run = threading.Thread.run

    def notifying_run(self: threading.Thread) -> None:
        started_at = _utc_now()
        error: BaseException | None = None
        traceback_text: str | None = None
        try:
            original_run(self)
        except BaseException as exc:
            error = exc
            traceback_text = traceback.format_exc()
            raise
        finally:
            try:
                notifier.send_thread_stopped(
                    thread_name=self.name,
                    started_at=started_at,
                    finished_at=_utc_now(),
                    error=error,
                    traceback_text=traceback_text,
                )
            except Exception as notify_error:
                print(
                    f"failed to send thread stop email for {self.name}: {notify_error}",
                    file=sys.stderr,
                )

    threading.Thread.run = notifying_run

    def uninstall() -> None:
        if threading.Thread.run is notifying_run:
            threading.Thread.run = original_run

    return uninstall


def install_thread_stop_email_notifications_from_env(
    prefix: str = "THREAD_NOTIFY_",
) -> Callable[[], None]:
    config = EmailConfig.from_env(prefix=prefix)
    return install_thread_stop_email_notifications(EmailNotifier(config))


class NotifyingThread(threading.Thread):
    def __init__(
        self,
        *args: object,
        notifier: EmailNotifier,
        **kwargs: object,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._notifier = notifier

    def run(self) -> None:
        started_at = _utc_now()
        error: BaseException | None = None
        traceback_text: str | None = None
        try:
            super().run()
        except BaseException as exc:
            error = exc
            traceback_text = traceback.format_exc()
            raise
        finally:
            self._notifier.send_thread_stopped(
                thread_name=self.name,
                started_at=started_at,
                finished_at=_utc_now(),
                error=error,
                traceback_text=traceback_text,
            )
