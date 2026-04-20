from __future__ import annotations

"""Legacy compatibility surface.

New code should import from ``poker_tracker``. This package remains as a
compatibility layer while the underlying implementation is migrated.
"""

from poker_vision.domain.models import HeroState, PlayerState, TableState

__all__ = [
    "EmailConfig",
    "EmailNotifier",
    "DEFAULT_THREAD_NOTIFY_RECIPIENTS",
    "HeroState",
    "NotifyingThread",
    "PlayerState",
    "TableState",
    "install_thread_stop_email_notifications",
    "install_thread_stop_email_notifications_from_env",
    "parse_image",
]

# 按需延迟导入兼容入口和线程通知能力。
def __getattr__(name: str):
    if name == "parse_image":
        from poker_vision.app.parse_table import parse_image

        return parse_image
    if name in {
        "DEFAULT_THREAD_NOTIFY_RECIPIENTS",
        "EmailConfig",
        "EmailNotifier",
        "NotifyingThread",
        "install_thread_stop_email_notifications",
        "install_thread_stop_email_notifications_from_env",
    }:
        from poker_vision.thread_notify import (
            DEFAULT_THREAD_NOTIFY_RECIPIENTS,
            EmailConfig,
            EmailNotifier,
            NotifyingThread,
            install_thread_stop_email_notifications,
            install_thread_stop_email_notifications_from_env,
        )

        return {
            "DEFAULT_THREAD_NOTIFY_RECIPIENTS": DEFAULT_THREAD_NOTIFY_RECIPIENTS,
            "EmailConfig": EmailConfig,
            "EmailNotifier": EmailNotifier,
            "NotifyingThread": NotifyingThread,
            "install_thread_stop_email_notifications": install_thread_stop_email_notifications,
            "install_thread_stop_email_notifications_from_env": install_thread_stop_email_notifications_from_env,
        }[name]
    raise AttributeError(f"module 'poker_vision' has no attribute {name!r}")
