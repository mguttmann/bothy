from enum import StrEnum


class CloudLogSubject(StrEnum):
    ACCOUNT = "account"
    SERVICE = "service"
    SESSION = "session"

    def __str__(self) -> str:
        return str(self.value)
