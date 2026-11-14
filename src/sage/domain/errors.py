"""Domain-level errors. Pure Python, no framework imports."""

from __future__ import annotations


class SageError(Exception):
    """Base class for every error Sage raises on purpose."""


class ParseError(SageError):
    """A document could not be parsed into passages."""


class IngestionError(SageError):
    """Ingestion of the corpus failed in a way that cannot be recovered per document."""


class VerificationError(SageError):
    """An extracted fact did not survive verbatim verification against its passage."""


class NotReadyError(SageError):
    """The knowledge base, indexes or providers are not ready to serve a request."""

    def __init__(self, reasons: tuple[str, ...]) -> None:
        super().__init__("; ".join(reasons) if reasons else "not ready")
        self.reasons = reasons


class ConversationNotFoundError(SageError):
    """The conversation id does not exist (surfaced as 404)."""


class UnknownProfileError(SageError):
    """A request asked for a model profile that is not configured."""

    def __init__(self, profile: str, allowed: tuple[str, ...]) -> None:
        super().__init__(f"unknown profile {profile!r}")
        self.profile = profile
        self.allowed = allowed


class ProviderError(SageError):
    """Base class for every error raised by an LLM provider adapter."""


class ProviderTimeout(ProviderError):
    """The provider did not answer within the configured timeout."""


class ProviderRateLimited(ProviderError):
    """The provider rejected the call because a rate limit was hit."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class ProviderUnavailable(ProviderError):
    """The provider is down, unreachable or answered with a server error."""


class ProviderBadResponse(ProviderError):
    """The provider answered, but the content is unusable (for example invalid JSON)."""


class ProviderAuthError(ProviderError):
    """The credentials were rejected. Never retried."""
