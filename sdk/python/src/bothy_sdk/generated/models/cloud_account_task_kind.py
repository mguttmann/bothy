from enum import StrEnum


class CloudAccountTaskKind(StrEnum):
    ACTIVATE = "activate"
    ADD = "add"
    REMOVE = "remove"
    SIGN_IN = "sign_in"

    def __str__(self) -> str:
        return str(self.value)
