"""Shared services for layout resolution and debug exports."""

from poker_vision.thread_notify import (
    EmailConfig,
    EmailNotifier,
    NotifyingThread,
    install_thread_stop_email_notifications,
    install_thread_stop_email_notifications_from_env,
)

__all__ = [
    "EmailConfig",
    "EmailNotifier",
    "NotifyingThread",
    "install_thread_stop_email_notifications",
    "install_thread_stop_email_notifications_from_env",
]
