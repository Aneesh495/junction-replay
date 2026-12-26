class JunctionError(ValueError):
    """An operator-facing failure with a stable machine-readable code."""

    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def require(condition, code, message):
    if not condition:
        raise JunctionError(code, message)
