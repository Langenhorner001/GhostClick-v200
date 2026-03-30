"""
Custom exception hierarchy for the Tor Browser automation system.
"""


class AutomationError(Exception):
    """Base exception for all automation errors."""


class URLBarNotFoundError(AutomationError):
    """
    Raised when the URL bar cannot be located on screen after all retries.

    Attributes:
        attempts: Number of detection attempts made before giving up.
        debug_screenshot: Path to the last debug screenshot (if captured).
    """

    def __init__(self, attempts: int = 0, debug_screenshot: str = "") -> None:
        self.attempts = attempts
        self.debug_screenshot = debug_screenshot
        super().__init__(
            f"URL bar not found after {attempts} attempt(s). "
            f"Debug screenshot: {debug_screenshot or 'not captured'}"
        )


class WindowLostError(AutomationError):
    """
    Raised when the target browser window can no longer be located or activated.

    Attributes:
        window_title: The title string that was searched for.
    """

    def __init__(self, window_title: str = "") -> None:
        self.window_title = window_title
        super().__init__(
            f"Browser window '{window_title}' lost — could not locate or activate."
        )


class PasteVerificationError(AutomationError):
    """
    Raised when a paste operation completes but subsequent verification fails.
    """

    def __init__(self, expected_url: str = "") -> None:
        self.expected_url = expected_url
        super().__init__(
            f"Paste verification failed for URL: {expected_url}"
        )


class MaxRetriesExceededError(AutomationError):
    """
    Raised when the circuit breaker trips after too many consecutive failures.

    Attributes:
        max_retries: Configured retry limit.
    """

    def __init__(self, max_retries: int = 10) -> None:
        self.max_retries = max_retries
        super().__init__(
            f"Max retries ({max_retries}) exceeded — aborting automation."
        )
