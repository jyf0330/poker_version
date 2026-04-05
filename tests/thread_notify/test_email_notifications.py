import threading
from datetime import datetime, timezone

import pytest

from poker_vision.thread_notify import (
    DEFAULT_THREAD_NOTIFY_RECIPIENTS,
    EmailConfig,
    EmailNotifier,
    NotifyingThread,
    install_thread_stop_email_notifications,
)

# 构造一个把邮件写入内存收件箱的测试通知器。
def build_notifier(outbox: list[object]) -> EmailNotifier:
    config = EmailConfig(
        smtp_host="smtp.example.com",
        smtp_port=587,
        username="demo",
        password="secret",
        from_addr="bot@example.com",
        to_addrs=("ops@example.com",),
    )
    return EmailNotifier(config, delivery_func=lambda message, _: outbox.append(message))

# 验证失败线程的通知邮件会包含异常和回溯信息。
def test_email_notifier_builds_failure_message() -> None:
    outbox: list[object] = []
    notifier = build_notifier(outbox)
    started_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    finished_at = datetime(2026, 1, 1, 0, 0, 5, tzinfo=timezone.utc)

    notifier.send_thread_stopped(
        thread_name="worker-1",
        started_at=started_at,
        finished_at=finished_at,
        error=RuntimeError("boom"),
        traceback_text="Traceback details",
    )

    message = outbox[0]
    assert message["Subject"] == "[thread-notify] FAILED: worker-1"
    body = message.get_content()
    assert "status: failed" in body
    assert "error_type: RuntimeError" in body
    assert "Traceback details" in body

# 验证安装全局钩子后，正常结束的线程也会发送停止通知。
def test_install_thread_stop_email_notifications_sends_on_success() -> None:
    outbox: list[object] = []
    notifier = build_notifier(outbox)
    uninstall = install_thread_stop_email_notifications(notifier)

    try:
        worker = threading.Thread(target=lambda: None, name="success-worker")
        worker.start()
        worker.join()
    finally:
        uninstall()

    assert len(outbox) == 1
    message = outbox[0]
    assert message["Subject"] == "[thread-notify] STOPPED: success-worker"
    assert "status: stopped" in message.get_content()

# 验证带通知能力的线程在失败时会发送失败通知。
def test_notifying_thread_sends_on_failure() -> None:
    outbox: list[object] = []
    notifier = build_notifier(outbox)
    # 构造一个会抛出异常的线程目标函数。
    def fail() -> None:
        raise ValueError("bad thread")

    worker = NotifyingThread(target=fail, name="failure-worker", notifier=notifier)

    with pytest.raises(ValueError, match="bad thread"):
        worker.run()

    assert len(outbox) == 1
    message = outbox[0]
    assert message["Subject"] == "[thread-notify] FAILED: failure-worker"
    body = message.get_content()
    assert "status: failed" in body
    assert "error_message: bad thread" in body

# 验证缺省收件人环境变量缺失时会回退到默认收件人配置。
def test_email_config_uses_default_recipient_when_to_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("THREAD_NOTIFY_SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("THREAD_NOTIFY_SMTP_PORT", "587")
    monkeypatch.setenv("THREAD_NOTIFY_FROM", "bot@example.com")
    monkeypatch.delenv("THREAD_NOTIFY_TO", raising=False)

    config = EmailConfig.from_env()

    assert config.to_addrs == DEFAULT_THREAD_NOTIFY_RECIPIENTS
