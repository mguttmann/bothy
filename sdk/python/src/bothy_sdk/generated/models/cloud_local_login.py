from enum import StrEnum


class CloudLocalLogin(StrEnum):
    ACTIVE = "active"
    AVAILABLE = "available"
    NONE = "none"

    def __str__(self) -> str:
        return str(self.value)
