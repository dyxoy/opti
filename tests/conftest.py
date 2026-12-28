"""Sur GitHub, chaque test raté est aussi écrit en annotation : le journal complet ne se lit pas de partout."""

from __future__ import annotations

import os


def pytest_runtest_logreport(report):
    if report.failed and os.environ.get("GITHUB_ACTIONS") == "true":
        texte = str(report.longrepr)[-3000:].replace("%", "%25").replace("\r", "").replace("\n", "%0A")
        print(f"\n::error title={report.nodeid.replace(',', ' ').replace(':', '.')}::{texte}")
