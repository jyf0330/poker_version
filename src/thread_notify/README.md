# Thread Notify

`thread_notify` 是当前推荐的线程结束通知入口。

最小接入方式：

```python
from thread_notify import install_thread_stop_email_notifications_from_env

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
