from enum import StrEnum


class CloudRunPlaceSource(StrEnum):
    CHANNEL = "channel"
    DEFAULT = "default"
    RUN = "run"
    SESSION = "session"
    THREAD = "thread"

    def __str__(self) -> str:
        return str(self.value)
