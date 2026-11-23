"""Custom exceptions (Exception Handling requirement)."""
class LCOError(Exception):
    """Base class: every app error is an LCOError, so routes can catch one type."""
class ValidationError(LCOError): pass
class NotFoundError(LCOError): pass
class AuthError(LCOError): pass
class BadCredentialsError(AuthError):
    """Wrong ID/password or wrong reset details. Only this one counts toward a lockout."""
class LockedError(AuthError):
    """Too many failed attempts: the account or address is locked for a while."""
class OutOfStockError(LCOError): pass
class LimitError(LCOError): pass
class InvalidTransitionError(LCOError): pass
class StorageError(LCOError): pass
