"""Application entrypoint for Group 2 Smart Parking Management Dashboard."""

from __future__ import annotations

import logging

from app.config import load_config
from app.web import create_app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

if __name__ == "__main__":
    cfg = load_config()
    app = create_app(config=cfg, start_mqtt=True)
    app.run(host=cfg.flask_host, port=cfg.flask_port, debug=False, threaded=True)
