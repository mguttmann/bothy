# SPDX-License-Identifier: Apache-2.0
"""Command line of the service: `run` and `check-config`, each with `--config <file>`."""

from __future__ import annotations

import argparse
import os
import signal
import sys
import threading
from collections.abc import Sequence
from pathlib import Path

from bothy_cloud_service.config import ConfigError, load_config
from bothy_cloud_service.service import StartError, serve

__all__ = ["main"]


def main(arguments: Sequence[str] | None = None) -> int:
    """Run one command; 0 after an orderly end, 2 when the configuration or the start fails."""
    parser = argparse.ArgumentParser(prog="bothy-cloud-service")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "check-config"):
        commands.add_parser(name).add_argument("--config", required=True, type=Path)
    chosen = parser.parse_args(arguments)
    try:
        config = load_config(chosen.config)
        if chosen.command == "check-config":
            print("config ok")
            return 0
        os.umask(0o077)
        stop = threading.Event()
        for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(number, lambda *_: stop.set())
        serve(config, stop)
    except (ConfigError, StartError) as error:
        print(f"bothy-cloud-service: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
