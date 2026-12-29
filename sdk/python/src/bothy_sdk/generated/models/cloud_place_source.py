from enum import StrEnum


class CloudPlaceSource(StrEnum):
    CHANNEL = "channel"
    DEFAULT = "default"
    THREAD = "thread"

    def __str__(self) -> str:
        return str(self.value)
