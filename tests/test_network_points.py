import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_only_two_modules_can_open_a_connection():
    server = ROOT / "plugins/law/server"
    users = []
    for path in sorted(server.rglob("*.py")):
        source = path.read_text()
        if path == server / "lawcore/reasons.py":
            source = source.removeprefix("from urllib.error import HTTPError, URLError\n")
        if re.search(r"\b(urllib|http\.client|socket|ssl|ftplib|smtplib)\b", source):
            users.append(path.relative_to(server).as_posix())
    assert users == ["install.py", "lawcore/official.py"]
