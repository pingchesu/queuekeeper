"""Typed QueueKeeper errors."""


class QueueKeeperError(Exception):
    """Base class for expected QueueKeeper failures."""


class ConfigurationError(QueueKeeperError):
    """Configuration is missing, malformed, or unsafe."""


class ValidationError(QueueKeeperError):
    """An event or delivery violates the public contract."""


class StoreConflictError(QueueKeeperError):
    """A durable state transition conflicts with existing state."""


class TransportError(QueueKeeperError):
    """A delivery transport failed before receiving a valid response."""
