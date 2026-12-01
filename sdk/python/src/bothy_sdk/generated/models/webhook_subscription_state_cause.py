from enum import StrEnum


class WebhookSubscriptionStateCause(StrEnum):
    APP_UNINSTALLED = "app_uninstalled"
    GAP = "gap"
    GONE = "gone"
    MAX_CONSECUTIVE_FAILURES = "max_consecutive_failures"
    MAX_PENDING = "max_pending"
    RETRY_MAX_AGE = "retry_max_age"

    def __str__(self) -> str:
        return str(self.value)
