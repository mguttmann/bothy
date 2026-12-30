from enum import StrEnum


class CloudAccountTaskState(StrEnum):
    CHECKING = "checking"
    DONE = "done"
    LINK = "link"
    REFUSED = "refused"
    WAITING = "waiting"

    def __str__(self) -> str:
        return str(self.value)
