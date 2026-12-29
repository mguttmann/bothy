from enum import StrEnum


class CloudActor(StrEnum):
    NOBODY = "nobody"
    OWNER = "owner"

    def __str__(self) -> str:
        return str(self.value)
