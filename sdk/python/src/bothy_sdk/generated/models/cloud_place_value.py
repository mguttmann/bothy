from enum import StrEnum


class CloudPlaceValue(StrEnum):
    CLOUD = "cloud"
    LOCAL = "local"

    def __str__(self) -> str:
        return str(self.value)
