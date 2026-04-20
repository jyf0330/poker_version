from thread_notify import EmailNotifier, NotifyingThread, install_thread_stop_email_notifications

from poker_vision.thread_notify import EmailNotifier as LegacyEmailNotifier


def test_thread_notify_has_canonical_public_imports() -> None:
    assert EmailNotifier is not None
    assert NotifyingThread is not None
    assert install_thread_stop_email_notifications is not None


def test_legacy_thread_notify_stays_compatible() -> None:
    assert LegacyEmailNotifier is EmailNotifier
