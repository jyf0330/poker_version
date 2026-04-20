# Thread Notify

`poker_vision.thread_notify` 现在只作为兼容入口保留。

新代码请改用：

```python
from thread_notify import install_thread_stop_email_notifications_from_env
```

默认收件人已经设置为 `wtxqwhw1234@163.com`。

如果没有显式设置 `THREAD_NOTIFY_TO`，线程结束邮件会默认发到这个邮箱。

最小接入方式：

```python
from poker_vision.thread_notify import install_thread_stop_email_notifications_from_env

install_thread_stop_email_notifications_from_env()
```

仍然需要提供 SMTP 发送配置：

- `THREAD_NOTIFY_SMTP_HOST`
- `THREAD_NOTIFY_SMTP_PORT`
- `THREAD_NOTIFY_FROM`
- `THREAD_NOTIFY_SMTP_USERNAME`
- `THREAD_NOTIFY_SMTP_PASSWORD`

可选：

- `THREAD_NOTIFY_TO`
- `THREAD_NOTIFY_USE_TLS`
- `THREAD_NOTIFY_USE_SSL`
- `THREAD_NOTIFY_TIMEOUT_SECONDS`
- `THREAD_NOTIFY_SUBJECT_PREFIX`
