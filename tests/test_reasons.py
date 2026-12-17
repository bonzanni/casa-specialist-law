import ssl
from urllib.error import HTTPError, URLError

import pytest

from lawcore.reasons import reason


PATH = "/MARKER/x"


@pytest.mark.parametrize("exc, expected", [
    (HTTPError(PATH, 403, PATH, {}, None), "HTTP 403"),
    (URLError(URLError(FileNotFoundError(2, "No such file or directory", PATH))),
     "No such file or directory"),
    (URLError("connection refused", filename=PATH), "connection refused"),
    (PermissionError(13, "Permission denied", PATH, None, PATH + "2"), "Permission denied"),
    (ssl.SSLError(1, "TLS failure", PATH), "TLS failure"),
    (ssl.SSLError(PATH), "SSLError"),
    (OSError(r"C:\MARKER\x"), "OSError"),
    (PermissionError(13, None, PATH), "PermissionError"),
    (OSError("offline"), "offline"),
    (ValueError("invalid input"), "invalid input"),
])
def test_reason(exc, expected):
    exc.add_note(PATH)
    result = reason(exc)
    assert "MARKER" not in result
    assert result == expected
