"""Download, verify and atomically install a published law store."""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
import fcntl
import hashlib
from http.client import HTTPException
import json
import lzma
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlsplit

import store
from lawcore import schema
from lawcore.schema import SCHEMA_VERSION, StoreInfo, StoreError, StoreNewer, StoreUnreadable

DEFAULT_REPO = "bonzanni/casa-law-data"
ENV_REPO = "CASA_PLUGIN_LAW_DATA_REPO"
ASSET_NAME = "law.sqlite.xz"
MANIFEST_NAME = "manifest.json"
LOCK_NAME = "law.install.lock"
STAGING_PREFIX = "law.staging."
DIGEST_NAME = "law.sqlite.sha256"
MAX_DOWNLOAD_BYTES = 1536 * 1024 * 1024
MAX_STORE_BYTES = 4 * 1024 ** 3
DOWNLOAD_TIMEOUT_S = 900.0
SOCKET_TIMEOUT_S = 30.0
MAX_JSON_BYTES = 4 * 1024 * 1024
MAX_REDIRECTS = 5
_CHUNK = 65536
_OCTET = "application/octet-stream"
_GITHUB_JSON = "application/vnd.github+json"
_REDIRECT_CODES = frozenset((301, 302, 303, 307, 308))
_DIGEST_RE = re.compile(r"^sha256:([0-9a-f]{64})$", re.IGNORECASE)
_NEWER = "the installed store was written by a newer version of the specialist; update the specialist"


class InstallError(Exception):
    pass


@dataclass(frozen=True)
class Release:
    tag: str
    asset_url: str
    asset_sha256: str
    manifest: dict


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _urlopen(request, timeout):
    return _OPENER.open(request, timeout=timeout)


def _https_host(url: str) -> str:
    if not isinstance(url, str):
        raise InstallError("invalid snapshot URL")
    parts = urlsplit(url)
    if parts.scheme.lower() != "https":
        raise InstallError(f"snapshot URL must use https, got {parts.scheme or 'no'} scheme")
    if not parts.hostname:
        raise InstallError("snapshot URL has no host")
    return parts.hostname.lower()


def _open_asset(url: str, deadline: float, accept: str = _OCTET):
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        if time.monotonic() > deadline:
            raise InstallError("download timed out while following redirects")
        _https_host(current)
        request = urllib.request.Request(current, headers={
            "User-Agent": "casa-law-setup", "Accept": accept,
        })
        try:
            return _urlopen(request, SOCKET_TIMEOUT_S)
        except urllib.error.HTTPError as exc:
            location = exc.headers.get("Location") if exc.headers else None
            code = exc.code
            exc.close()
            if code not in _REDIRECT_CODES or not location:
                raise InstallError(f"download failed: HTTP {code}") from None
            # https-only applies to every hop, not just the first: a redirect
            # to http would hand the snapshot and the pinned hash to the same
            # network position.
            current = urljoin(current, location)
            _https_host(current)
        except urllib.error.URLError as exc:
            raise InstallError(f"download failed: {exc.reason}") from None
    raise InstallError(f"download failed: more than {MAX_REDIRECTS} redirects")


def _download(url: str, dest: Path, *,
              max_bytes: int, timeout: float) -> tuple[str, int]:
    """Stream the asset to *dest*, returning (sha256 hex, byte count)."""
    deadline = time.monotonic() + timeout
    response = _open_asset(url, deadline)
    digest = hashlib.sha256()
    total = 0
    try:
        declared = response.headers.get("Content-Length") if response.headers else None
        if declared and declared.strip().isdigit() and int(declared) > max_bytes:
            raise InstallError(
                f"asset declares {int(declared)} bytes, over the "
                f"{max_bytes}-byte cap")
        with open(dest, "wb") as fh:
            while True:
                # Both limits are checked per chunk rather than after the
                # loop. A cap tested at the end has already let the disk
                # fill, and a stalled or endless stream never reaches the
                # end to be tested at all.
                if time.monotonic() > deadline:
                    raise InstallError(f"download exceeded {timeout:g}s")
                chunk = response.read1(_CHUNK)
                # Check AFTER the read as well. A server that dribbles bytes
                # often enough to keep the socket timeout at bay can hold a
                # single blocking read open indefinitely, and an EOF arriving
                # past the deadline would otherwise be accepted as a complete,
                # successful download.
                if time.monotonic() > deadline:
                    raise InstallError(f"download exceeded {timeout:g}s")
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise InstallError(
                        f"download exceeded the {max_bytes}-byte cap")
                digest.update(chunk)
                fh.write(chunk)
    finally:
        response.close()
    return digest.hexdigest(), total


def get_json(url: str, *, timeout: float = SOCKET_TIMEOUT_S * 2) -> dict:
    deadline = time.monotonic() + timeout
    response = _open_asset(url, deadline, accept=_GITHUB_JSON)
    try:
        body = response.read(MAX_JSON_BYTES + 1)
    finally:
        response.close()
    if len(body) > MAX_JSON_BYTES:
        raise InstallError(f"{url} answered with more than {MAX_JSON_BYTES} bytes")
    try:
        value = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise InstallError(f"{url} did not answer with JSON") from None
    if not isinstance(value, dict):
        raise InstallError(f"{url} did not answer with a JSON object")
    return value


def published_sha256(asset: dict) -> str | None:
    """The sha256 GitHub publishes for a release asset (`digest`), or None
    when the asset carries none."""
    match = _DIGEST_RE.match(str(asset.get("digest") or ""))
    return match.group(1).lower() if match else None


def latest_release(repo: str) -> Release:
    try:
        release = get_json(f"https://api.github.com/repos/{repo}/releases/latest")
        assets = {asset["name"]: asset for asset in release["assets"]}
        asset = assets[ASSET_NAME]
        digest = published_sha256(asset)
        if not digest:
            raise InstallError(f"no published sha256 digest for {ASSET_NAME}")
        manifest = get_json(assets[MANIFEST_NAME]["browser_download_url"])
        return Release(release["tag_name"], asset["browser_download_url"], digest, manifest)
    except (KeyError, TypeError, ValueError, OSError, HTTPException) as exc:
        raise InstallError(str(exc)) from exc


@contextmanager
def _lock(data_dir):
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        with (data_dir / LOCK_NAME).open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise InstallError("another install is running") from None
            yield
    except OSError as exc:
        raise InstallError(str(exc)) from exc


def _sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _valid_day(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


def _valid_build(value):
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").isoformat() + "Z" == value
    except (TypeError, ValueError):
        return False


def _release_dates(release):
    day = release.manifest.get("snapshot_date")
    built = release.manifest.get("built_at")
    if not _valid_day(day):
        raise InstallError(f"release {release.tag} has a malformed snapshot date")
    if not _valid_build(built):
        raise InstallError(f"release {release.tag} has a malformed build time")
    return day, built


def _inspect(data_dir, *, deep):
    """Return the sound store and whether its digest was verified.

    Only a verified file can claim the age protection of an older schema.
    """
    path = data_dir / store.STORE_NAME
    try:
        path.stat()
        if deep:
            expected = (data_dir / DIGEST_NAME).read_bytes().strip()
            if _sha256(path).encode() != expected:
                return None, False
    except FileNotFoundError:
        return None, False
    except OSError as exc:
        raise StoreUnreadable(str(exc)) from exc
    try:
        info = schema.check_store(path)
    except StoreError:
        return None, deep
    if not _valid_day(info.snapshot_date) or not _valid_build(info.built_at):
        return None, deep
    return info, deep


def installed(data_dir: Path, *, deep: bool = False) -> StoreInfo | None:
    if deep:
        with _lock(data_dir):
            return _inspect(data_dir, deep=True)[0]
    return _inspect(data_dir, deep=False)[0]


def _check_release(release, data_dir):
    m = release.manifest
    if m["schema_version"] != SCHEMA_VERSION:
        raise InstallError("this snapshot needs a newer version of the specialist")
    _release_dates(release)
    asset, size = m["asset_bytes"], m["store_bytes"]
    if type(asset) is not int or type(size) is not int or min(asset, size) < 0:
        raise InstallError("invalid snapshot size")
    if asset > MAX_DOWNLOAD_BYTES or size > MAX_STORE_BYTES:
        raise InstallError(f"snapshot too large: {asset} compressed bytes, {size} store bytes")
    if shutil.disk_usage(data_dir)[2] < asset + size + 64 * 1024 ** 2:
        raise InstallError("not enough free space for the snapshot")
    if release.asset_sha256 != m["asset_sha256"]:
        raise InstallError("published digest differs from the manifest")


def _stage(release, staging):
    m = release.manifest
    asset = staging / ASSET_NAME
    path = staging / store.STORE_NAME
    digest, length = _download(release.asset_url, asset, max_bytes=m["asset_bytes"],
                               timeout=DOWNLOAD_TIMEOUT_S)
    if length != m["asset_bytes"] or digest != m["asset_sha256"]:
        raise InstallError("download size or digest differs from the manifest")

    total = 0
    digest = hashlib.sha256()
    with lzma.open(asset, "rb") as source, open(path, "wb") as dest:
        while chunk := source.read(_CHUNK):
            total += len(chunk)
            if total > m["store_bytes"]:
                raise InstallError("store is larger than its manifest says")
            digest.update(chunk)
            dest.write(chunk)
    if total != m["store_bytes"] or digest.hexdigest() != m["store_sha256"]:
        raise InstallError("store hash or size differs from the manifest")

    try:
        info = schema.check_store(path, index=True)
    except (StoreError, StoreUnreadable, StoreNewer) as exc:
        raise InstallError(f"could not verify the downloaded store: {exc}") from exc
    if {k: getattr(info, k) for k in ("regulations", "versions", "units")} != m["counts"]:
        raise InstallError("store counts differ from the manifest")
    for key in ("snapshot_date", "built_at"):
        if getattr(info, key) != m[key]:
            raise InstallError(f"store {key} differs from the manifest")
    if _sha256(path) != m["store_sha256"]:
        raise InstallError("store hash changed during verification")
    return path


def _check_age(release, data_dir):
    try:
        current, verified = _inspect(data_dir, deep=True)
        if current:
            day, built = current.snapshot_date, current.built_at
        else:
            path = data_dir / store.STORE_NAME
            if not path.exists():
                return ""
            identity = schema.identity(path)
            if identity is None:
                return ""
            version, day, built = identity
            valid_day, valid_build = _valid_day(day), _valid_build(built)
            if not verified or version >= SCHEMA_VERSION or not (valid_day and valid_build):
                if ((valid_build and release.manifest["built_at"] < built)
                        or (valid_day and release.manifest["snapshot_date"] < day)):
                    return f"; this is older than the damaged store it replaced (snapshot of {day})"
                return ""
    except StoreUnreadable as exc:
        raise InstallError(f"could not read the installed store: {exc}") from exc
    except StoreNewer:
        raise InstallError(_NEWER) from None

    if release.manifest["built_at"] <= built:
        raise InstallError("not newer than the installed snapshot")
    if release.manifest["snapshot_date"] < day:
        raise InstallError(f"release {release.tag} describes an earlier day than the installed snapshot")
    return ""


def _commit(path, data_dir, release):
    m = release.manifest
    result = f"installed the snapshot of {m['snapshot_date']}" + _check_age(release, data_dir)
    with path.open("rb") as f:
        os.fsync(f.fileno())
    try:
        os.replace(path, data_dir / store.STORE_NAME)
        # From here on the store is installed. A missing digest costs a download.
        try:
            digest = path.parent / DIGEST_NAME
            digest.write_text(m["store_sha256"])
            os.replace(digest, data_dir / DIGEST_NAME)
        except OSError as exc:
            result += f"; the store digest could not be saved: {exc}"
        try:
            fd = os.open(data_dir, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError as exc:
            result += f"; the folder could not be synced: {exc}"
        return result
    finally:
        store.reset()


def install_store(release: Release, data_dir: Path) -> str:
    with _lock(data_dir):
        for entry in data_dir.iterdir():
            if entry.name.startswith(STAGING_PREFIX) and not entry.is_symlink() and entry.is_dir():
                shutil.rmtree(entry)
        result = None
        try:
            _check_release(release, data_dir)
            with tempfile.TemporaryDirectory(dir=data_dir, prefix=STAGING_PREFIX) as staging:
                path = _stage(release, Path(staging))
                result = _commit(path, data_dir, release)
        except OSError as exc:
            if result is None:
                raise
            result += f"; the staging folder could not be removed: {exc}"
        except (KeyError, TypeError, ValueError, HTTPException, EOFError, lzma.LZMAError) as exc:
            raise InstallError(str(exc)) from exc
        return result


def _run(data_dir, *, setup, install):
    try:
        current = installed(data_dir, deep=install)
    except StoreNewer:
        return _NEWER
    except StoreUnreadable as exc:
        return f"could not read the installed store: {exc}"
    except InstallError as exc:
        return str(exc)
    if setup and current:
        return f"kept the snapshot of {current.snapshot_date}"

    try:
        release = latest_release(os.environ.get(ENV_REPO, DEFAULT_REPO))
        day, built = _release_dates(release)
        if current:
            if day < current.snapshot_date:
                return "the latest release describes an earlier day than the installed snapshot; not installed"
            if built == current.built_at:
                return "up to date"
            if built < current.built_at:
                return "the latest release is not newer than the installed snapshot"
            if not install:
                return f"a newer snapshot is published: {day}"
        elif not install:
            return f"no sound store is installed; the latest snapshot is of {day}"
    except (InstallError, OSError, KeyError, TypeError) as exc:
        return f"could not check for a newer snapshot: {exc}"
    try:
        return install_store(release, data_dir)
    except InstallError as exc:
        return str(exc)


def setup(args: dict, data_dir: Path) -> str:
    return _run(data_dir, setup=True, install=True)


def update(args: dict, data_dir: Path) -> str:
    return _run(data_dir, setup=False, install=args.get("install") is True)
