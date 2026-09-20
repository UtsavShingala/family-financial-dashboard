"""Access to config/routes.yaml."""

from functools import lru_cache
from typing import Any

import yaml

from financial_dashboard.core.settings import settings


@lru_cache
def routes() -> dict[str, Any]:
    return yaml.safe_load((settings.config_dir / "routes.yaml").read_text(encoding="utf-8"))


def route(*keys: str) -> str:
    node: Any = routes()
    for k in keys:
        node = node[k]
    return str(node)
