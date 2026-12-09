"""Custom application exceptions for upstream provider errors."""


class UpstreamServiceError(Exception):
    """Raised when an external geospatial provider fails or rate-limits."""

    def __init__(self, status_code: int, message: str, provider: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.provider = provider
