import hashlib
import http.client
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from lawcore.versions import Version

HOST = "repository.officiele-overheidspublicaties.nl"
MAX_MANIFEST_BYTES = 8 * 1024 * 1024
MAX_VERSION_BYTES = 64 * 1024 * 1024
MANIFEST_TIMEOUT_S = 20.0
VERSION_TIMEOUT_S = 60.0


class OfficialError(Exception):
    pass


@dataclass(frozen=True)
class Text:
    data: bytes
    sha512: str
    digest_checked: bool


def manifest_url(bwb_id: str) -> str:
    if not re.fullmatch(r"BWB[A-Z]\d{1,7}", bwb_id, flags=re.ASCII):
        raise ValueError("invalid regulation identifier")
    return f"https://{HOST}/bwb/{bwb_id}/manifest.xml"


def version_url(bwb_id: str, label: str) -> str:
    manifest_url(bwb_id)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}_\d{1,2}", label, flags=re.ASCII):
        raise ValueError("invalid version label")
    return f"https://{HOST}/bwb/{bwb_id}/{label}/xml/{bwb_id}_{label}.xml"


def accept(data: bytes, version: Version) -> Text:
    digest = hashlib.sha512(data).hexdigest()
    checked = digest == version.listed_sha512
    if not checked and version.digest_usable:
        raise OfficialError("digest mismatch")
    return Text(data, digest, checked)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _urlopen(request, timeout):
    return urllib.request.build_opener(_NoRedirect()).open(request, timeout=timeout)


def _fetch(url: str, cap: int, timeout: float) -> bytes:
    deadline = time.monotonic() + timeout
    try:
        request = urllib.request.Request(url)
        with _urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise OfficialError(f"HTTP status {response.status}")
            length_header = response.headers.get("Content-Length")
            try:
                length = int(length_header) if length_header is not None else None
            except ValueError as exc:
                raise OfficialError("invalid content length") from exc
            if length is not None and (length < 0 or length > cap):
                raise OfficialError("content length exceeds limit")
            chunks = []
            size = 0
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise OfficialError("timeout")
                # Restrict each socket read to the remaining overall time.
                try:
                    response.fp.raw._sock.settimeout(remaining)
                except AttributeError:
                    pass
                read = getattr(response, "read1", response.read)
                chunk = read(min(65536, cap + 1 - size))
                if time.monotonic() >= deadline:
                    raise OfficialError("timeout")
                if not chunk:
                    break
                size += len(chunk)
                if size > cap:
                    raise OfficialError("body exceeds limit")
                chunks.append(chunk)
            if length is not None and size != length:
                raise OfficialError("content length mismatch")
            return b"".join(chunks)
    except (OSError, urllib.error.URLError, http.client.HTTPException) as exc:
        raise OfficialError(str(exc)) from exc


def fetch_manifest(bwb_id: str) -> bytes:
    return _fetch(manifest_url(bwb_id), MAX_MANIFEST_BYTES, MANIFEST_TIMEOUT_S)


def fetch_version(bwb_id: str, version: Version) -> Text:
    if not version.has_xml:
        raise OfficialError("no text")
    return accept(_fetch(version_url(bwb_id, version.label), MAX_VERSION_BYTES, VERSION_TIMEOUT_S), version)
