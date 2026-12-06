class DomainError(Exception):
    pass


class MissingError(DomainError):
    pass


class ForbiddenError(DomainError):
    pass


class UnauthorizedError(DomainError):
    pass


class ConflictError(DomainError):
    pass


class InvalidError(DomainError):
    pass
