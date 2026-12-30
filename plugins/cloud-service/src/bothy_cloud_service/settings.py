# SPDX-License-Identifier: Apache-2.0
"""The values of the client layer (docs/spec/28-cloud-agents.md, section 12)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

__all__ = ["CLOCK_SKEW", "SILENCE", "ClientSettings", "Silence"]

CLOCK_SKEW = 60.0
"""Seconds by which the clocks of this host and of the service may differ (section 6)."""


@dataclass(frozen=True)
class Silence:
    """After how many seconds without any new entry open work no longer counts (section 7.3).

    Attributes:
        command: `cloud.command_silence`, for all that runs in the client or on its machine alone:
            commands, watches and calls of tools. The machine went about 7.5 minutes after the end
            of a turn in the one measurement.
        agent: `cloud.agent_silence`, for agents and workflows; they can work for long without an
            entry in this transcript.
    """

    command: float = 3600.0
    agent: float = 14400.0


SILENCE = Silence()
"""The default values."""


@dataclass(frozen=True)
class ClientSettings:
    """Which client runs with which login, and how long each wait may last.

    Attributes:
        client: absolute path of the client program.
        config_dir: the login folder of the account, never the everyday one of the user.
        work_dir: private folder in which every send and read gets its own empty folder.
        launch_timeout: `cloud.launch_timeout` in seconds.
        send_timeout: `cloud.send_timeout` in seconds.
        read_timeout: `cloud.read_timeout` in seconds, for all pages of one read.
        kill_grace: `cloud.kill_grace` in seconds.
        arrival_timeout: `cloud.arrival_timeout` in seconds.
        unreadable_reads: `cloud.unreadable_reads`.
        turn_settle: `cloud.turn_settle` in seconds.
        report_timeout: `cloud.report_timeout` in seconds.
        silence: `cloud.command_silence` and `cloud.agent_silence` in seconds.
        message_max_bytes: `cloud.message_max_bytes`.
        transcript_max_bytes: `cloud.transcript_max_bytes`, for one read.
        transcript_page_entries: `cloud.transcript_page_entries`.
    """

    client: Path
    config_dir: Path
    work_dir: Path
    launch_timeout: float = 180.0
    send_timeout: float = 120.0
    read_timeout: float = 180.0
    kill_grace: float = 10.0
    arrival_timeout: float = 1800.0
    unreadable_reads: int = 3
    turn_settle: float = 10.0
    report_timeout: float = 900.0
    silence: Silence = SILENCE
    message_max_bytes: int = 48000
    transcript_max_bytes: int = 67108864
    transcript_page_entries: int = 1000
