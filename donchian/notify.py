"""Optional webhook notification (Discord or Telegram). Off unless NOTIFY_ENABLED=1."""
from __future__ import annotations

import logging

from .config import Settings

log = logging.getLogger(__name__)


def send(cfg: Settings, text: str) -> bool:
    if not cfg.notify_enabled or not cfg.notify_webhook_url:
        return False
    try:
        import requests
        url = cfg.notify_webhook_url
        if "api.telegram.org" in url:
            body = {"chat_id": cfg.notify_telegram_chat_id, "text": text[:4000]}
        else:  # Discord-style webhook
            body = {"content": "```\n" + text[:1900] + "\n```"}
        r = requests.post(url, json=body, timeout=10)
        if r.status_code >= 300:
            log.warning("notification failed: HTTP %s", r.status_code)
            return False
        return True
    except Exception as e:  # never let a notification break trading
        log.warning("notification failed: %s", type(e).__name__)
        return False
