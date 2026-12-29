from enum import StrEnum


class CloudLogAction(StrEnum):
    CHANGED = "changed"
    STARTED = "started"
    STOPPED = "stopped"

    def __str__(self) -> str:
        return str(self.value)
