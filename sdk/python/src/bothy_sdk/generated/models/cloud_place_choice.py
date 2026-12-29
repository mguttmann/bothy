from enum import StrEnum


class CloudPlaceChoice(StrEnum):
    CLOUD = "cloud"
    INHERIT = "inherit"
    LOCAL = "local"

    def __str__(self) -> str:
        return str(self.value)
