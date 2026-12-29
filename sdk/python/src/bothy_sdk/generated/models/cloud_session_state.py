from enum import StrEnum


class CloudSessionState(StrEnum):
    FINISHED = "finished"
    FINISHED_WITHOUT_MARKER = "finished_without_marker"
    LAUNCHING = "launching"
    LAUNCH_FAILED = "launch_failed"
    LIMIT_REACHED = "limit_reached"
    LOGIN_EXPIRED = "login_expired"
    MACHINE_LOST = "machine_lost"
    MESSAGE_UNCLEAR = "message_unclear"
    OUT_OF_TIME = "out_of_time"
    SENDING = "sending"
    SETTLING = "settling"
    STARTING = "starting"
    STARTS_PAUSED = "starts_paused"
    STOPPED = "stopped"
    STOPPING = "stopping"
    UNKNOWN_DIALOG = "unknown_dialog"
    UNREADABLE = "unreadable"
    WAITING_ACCOUNT = "waiting_account"
    WAITING_PLACE = "waiting_place"
    WORKING = "working"

    def __str__(self) -> str:
        return str(self.value)
