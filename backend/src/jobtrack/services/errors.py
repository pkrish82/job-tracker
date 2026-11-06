"""Service-layer errors. main.py maps them to HTTP responses so routers stay thin."""


class NotFoundError(Exception):
    """The row does not exist or belongs to another user. Both look the same (404)."""

    def __init__(self, resource: str) -> None:
        super().__init__(f"{resource} not found")
        self.detail = f"{resource} not found"


class ConflictError(Exception):
    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class PayloadTooLargeError(Exception):
    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class InvalidInputError(Exception):
    """Input that passed schema validation but is invalid against stored data."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail
