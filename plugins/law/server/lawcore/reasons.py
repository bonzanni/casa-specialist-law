from urllib.error import HTTPError, URLError


def reason(exc: BaseException) -> str:
    if isinstance(exc, HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, URLError):
        return exc.reason if isinstance(exc.reason, str) else reason(exc.reason)
    if isinstance(exc, OSError):
        if exc.strerror:
            return exc.strerror
        first = exc.args[0] if exc.args else None
        if isinstance(first, str) and "/" not in first and "\\" not in first:
            return first
        return type(exc).__name__
    return str(exc)
