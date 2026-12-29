from enum import StrEnum


class CloudAccountUse(StrEnum):
    CLOUD = "cloud"
    LOCAL = "local"

    def __str__(self) -> str:
        return str(self.value)
