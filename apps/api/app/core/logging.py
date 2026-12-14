"""Structured application logging with request correlation and secret redaction."""

from contextvars import ContextVar
import logging
import re

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")

_REDACT_PATTERNS = [
    (re.compile(r"postgres(?:ql)?://[^\s\"']+", re.IGNORECASE), "postgresql://[REDACTED]"),
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1[REDACTED]"),
    (
        re.compile(r"(password|passwd|secret|token|apikey|api_key)\s*[=:]\s*[^\s,;\"']+", re.IGNORECASE),
        r"\1=[REDACTED]",
    ),
]


def redact_secrets(message: str) -> str:
    """Scrub database URIs, bearer tokens, and secret key-value pairs from log text."""
    cleaned = message
    for pattern, replacement in _REDACT_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


class SecretRedactingFilter(logging.Filter):
    """Logging filter that injects request_id and redacts sensitive substrings."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get("-")
        rendered = record.getMessage()
        redacted = redact_secrets(rendered)
        if redacted != rendered:
            record.msg = redacted
            record.args = ()
        return True


def configure_logging(environment: str = "development") -> None:
    """Configure root logging once with structured fields and secret redaction."""
    root = logging.getLogger()
    if getattr(root, "_grambiz_configured", False):
        return

    level = logging.INFO if environment != "test" else logging.WARNING
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s [req=%(request_id)s] %(name)s: %(message)s"
        )
    )
    handler.addFilter(SecretRedactingFilter())
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
    root._grambiz_configured = True  # type: ignore[attr-defined]
