import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.xfail(strict=True, reason="install.py is created in Task 9")
def test_only_two_modules_can_open_a_connection():
    server = ROOT / "plugins/law/server"
    users = sorted(p.relative_to(server).as_posix() for p in server.rglob("*.py")
                   if re.search(r"\b(urllib|http\.client|socket|ssl|ftplib|smtplib)\b", p.read_text()))
    assert users == ["install.py", "lawcore/official.py"]
