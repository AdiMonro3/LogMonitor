"""Domain-level exceptions raised by the service layer.

Services stay framework-agnostic (a worker can call them just like a route can),
so they never raise FastAPI's ``HTTPException``. Instead they raise these errors,
and the HTTP layer is responsible for translating them into status codes.
"""


class ServiceError(Exception):
    """Base class for all service-layer errors."""


class NotFoundError(ServiceError):
    """A requested record does not exist (or isn't visible to this tenant)."""


class ConflictError(ServiceError):
    """The operation violates a uniqueness/state constraint (e.g. duplicate slug)."""


class AuthError(ServiceError):
    """Authentication failed — unknown, revoked, or otherwise invalid credential."""
