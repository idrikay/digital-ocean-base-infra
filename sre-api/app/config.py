"""Runtime configuration, read from environment variables.

Settings are resolved lazily (and cached) so tests can override them by
setting env vars and calling ``get_settings.cache_clear()``.
"""

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    victoria_metrics_url: str
    alertmanager_url: str
    grafana_url: str
    grafana_api_key: str
    sre_api_base: str
    reports_dir: str
    postmortems_dir: str
    runbooks_dir: str
    anthropic_api_key: str
    anthropic_model: str
    agent_max_iterations: int
    telegram_bot_token: str
    telegram_chat_id: str
    webhook_token: str


@lru_cache
def get_settings() -> Settings:
    reports_dir = os.getenv("REPORTS_DIR", "/reports")
    return Settings(
        victoria_metrics_url=os.getenv("VICTORIA_METRICS_URL", "http://victoria-metrics.monitoring:8428"),
        alertmanager_url=os.getenv("ALERTMANAGER_URL", "http://alertmanager.monitoring:9093"),
        grafana_url=os.getenv("GRAFANA_URL", "http://monitoring-grafana.monitoring:8080"),
        grafana_api_key=os.getenv("GRAFANA_API_KEY", ""),
        sre_api_base=os.getenv("SRE_API_BASE", "http://sre-api.sre-tools:8000"),
        reports_dir=reports_dir,
        postmortems_dir=os.getenv("POSTMORTEMS_DIR", os.path.join(reports_dir, "postmortems")),
        runbooks_dir=os.getenv("RUNBOOKS_DIR", "/runbooks"),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", ""),
        anthropic_model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
        agent_max_iterations=int(os.getenv("AGENT_MAX_ITERATIONS", "6")),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
        webhook_token=os.getenv("WEBHOOK_TOKEN", ""),
    )
