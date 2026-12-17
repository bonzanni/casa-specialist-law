from contextlib import closing, contextmanager
from datetime import date
import errno
import fcntl
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import sys
import time
from urllib.error import HTTPError

import pytest

import install as inst
import store as store_mod
from lawcore import schema
from lawcore.schema import StoreNewer
from helpers import build_store as make_store, replace_store


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    folder = tmp_path / "data"
    folder.mkdir()
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(folder))
    store_mod.reset()
    yield folder
    store_mod.reset()


def build_store(data_dir, **kwargs):
    replace_store(data_dir, **kwargs)
    return data_dir / "law.sqlite"


@contextmanager
def holding_install_lock(folder):
    with (folder / inst.LOCK_NAME).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def kind_of(fd):
    return "dir" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file"


def stored_meta(folder, key):
    with closing(sqlite3.connect(folder / "law.sqlite")) as db:
        return db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()[0]


@pytest.fixture
def damage():
    def corrupt(path):
        with closing(sqlite3.connect(path)) as db:
            page = db.execute("SELECT rootpage FROM sqlite_master WHERE name='unit'").fetchone()[0]
            size = db.execute("PRAGMA page_size").fetchone()[0]
        with path.open("r+b") as f:
            f.seek((page - 1) * size)
            f.write(bytes(size))
    return corrupt


class Response(io.BytesIO):
    headers = {}


class Trickle(Response):
    def read1(self, n):
        time.sleep(0.01)
        return b"x"

    def read(self, n):
        pytest.fail("download must use read1")


class Transport:
    def __init__(self, release, asset):
        self.release = release
        self.asset = asset
        self.asset_requests = 0
        self.failure = self.callback = None

    def before_download(self, callback):
        self.callback = callback

    def fail(self, failure, monkeypatch):
        self.failure = failure

        def full(*args):
            raise OSError("disk full")

        if failure == "replace_raises":
            monkeypatch.setattr(os, "replace", full)
        if failure in ("disk_full_on_write", "disk_full_on_decompress"):
            name = inst.ASSET_NAME if failure == "disk_full_on_write" else "law.sqlite"

            def open_file(path, mode):
                if mode == "wb" and Path(path).name == name:
                    return type("FullDisk", (io.BytesIO,), {"write": full})()
                return open(path, mode)
            monkeypatch.setattr(inst, "open", open_file, raising=False)

    def __call__(self, request, timeout):
        url = request.full_url
        rel = self.release
        manifest_url = "https://example.org/manifest.json"
        if url.endswith("/releases/latest"):
            assets = [
                dict(name=inst.ASSET_NAME, browser_download_url=rel.asset_url,
                     digest="sha256:" + rel.asset_sha256),
                dict(name=inst.MANIFEST_NAME, browser_download_url=manifest_url),
            ]
            return Response(json.dumps(dict(tag_name=rel.tag, assets=assets)).encode())
        if url == manifest_url:
            return Response(json.dumps(rel.manifest).encode())
        assert url == rel.asset_url
        self.asset_requests += 1
        if self.callback:
            self.callback()
        if self.failure == "http_500":
            raise HTTPError(url, 500, "error", {}, None)
        if self.failure == "redirect_to_http":
            raise HTTPError(url, 302, "redirect", {"Location": "http://example.org/file"}, None)
        if self.failure == "stall":
            raise TimeoutError("stalled")
        if self.failure == "trickle":
            return Trickle()
        if self.failure == "cut_after_half":
            return Response(self.asset[:len(self.asset) // 2])
        return Response(self.asset)


@pytest.fixture
def published(tmp_path_factory, monkeypatch):
    transports = {}

    def fetch(request, timeout):
        transport = transports.get(request.full_url, next(reversed(transports.values())))
        return transport(request, timeout)

    monkeypatch.setattr(inst, "_urlopen", fetch)

    def publish(snapshot_date="2026-12-14", built_at=None, marker=None, manifest_overrides=None, **options):
        path = make_store(tmp_path_factory.mktemp("release"), snapshot_date=snapshot_date, built_at=built_at, **options)
        if marker:
            with closing(sqlite3.connect(path)) as db:
                db.execute("UPDATE unit SET text=text || ? WHERE id=(SELECT min(id) FROM unit)", (marker,))
                db.execute("INSERT INTO unit_fts(unit_fts) VALUES('rebuild')")
                db.commit()
        info = schema.check_store(path)
        raw = path.read_bytes()
        asset = lzma.compress(raw)
        digest = hashlib.sha256(asset).hexdigest()
        manifest = dict(schema_version=info.schema_version, snapshot_date=snapshot_date,
                        built_at=info.built_at, store_bytes=len(raw), store_sha256=hashlib.sha256(raw).hexdigest(),
                        asset_bytes=len(asset), asset_sha256=digest,
                        counts={k: getattr(info, k) for k in ("regulations", "versions", "units")})
        manifest.update(manifest_overrides or {})
        rel = inst.Release(info.built_at, f"https://example.org/{digest}/law.sqlite.xz", digest, manifest)
        transport = Transport(rel, asset)
        transports[rel.asset_url] = transport
        return rel, transport
    return publish


@pytest.fixture
def latest(monkeypatch):
    def set_latest(value):
        def resolve(repo):
            if isinstance(value, Exception):
                raise value
            return value
        monkeypatch.setattr(inst, "latest_release", resolve)
    return set_latest


@pytest.fixture
def no_network(monkeypatch):
    @contextmanager
    def guard():
        with monkeypatch.context() as patch:
            patch.setattr(inst, "_urlopen", lambda *a: pytest.fail("unexpected request"))
            yield
    return guard


@pytest.fixture
def server_process():
    class Server:
        def __init__(self, folder):
            self.proc = subprocess.Popen(
                [sys.executable, str(Path(store_mod.__file__).with_name("law_server.py"))],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                env=dict(os.environ, CLAUDE_PLUGIN_DATA=str(folder)))

        def call(self, name):
            request = dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(name=name, arguments={}))
            self.proc.stdin.write(json.dumps(request) + "\n")
            self.proc.stdin.flush()
            return json.loads(self.proc.stdout.readline())["result"]["content"][0]["text"]

    servers = []

    def start(folder):
        server = Server(folder)
        servers.append(server)
        return server

    yield start
    for server in servers:
        server.proc.stdin.close()
        server.proc.wait(timeout=5)
        server.proc.stdout.close()


# tests/test_install.py  (helpers: published(**overrides) builds a real store, compresses it, returns
#  (Release, transport); transport serves the asset and can be told to fail; built_at defaults to 03:00:00Z of the snapshot date)
def test_first_install(data_dir, published):
    rel, _ = published()
    assert "installed the snapshot of 2026-12-14" in inst.install_store(rel, data_dir)
    assert inst.installed(data_dir).built_at == rel.manifest["built_at"]
    assert sorted(p.name for p in data_dir.iterdir()) == ["law.install.lock", "law.sqlite", "law.sqlite.sha256"]

@pytest.mark.parametrize("override, message", [
    (dict(schema_version=2), "newer version of the specialist"),
    (dict(asset_sha256="00" * 32), "digest"),
    (dict(store_sha256="00" * 32), "store hash"),
    (dict(counts={"regulations": 1, "versions": 1, "units": 1}), "counts"),
    (dict(built_at="2026-12-14T03:00:01Z"), "built_at"),
    (dict(asset_bytes=inst.MAX_DOWNLOAD_BYTES + 1), "too large"),
    (dict(store_bytes=10), "larger than its manifest says"),
])
def test_a_snapshot_that_fails_a_check_is_refused_and_the_old_store_stays(data_dir, published, override, message):
    old, _ = published(snapshot_date="2026-12-07"); inst.install_store(old, data_dir)
    before = (data_dir / "law.sqlite").read_bytes()
    bad, _ = published(snapshot_date="2026-12-14", manifest_overrides=override)
    with pytest.raises(inst.InstallError, match=message):
        inst.install_store(bad, data_dir)
    assert (data_dir / "law.sqlite").read_bytes() == before
    assert sorted(p.name for p in data_dir.iterdir()) == ["law.install.lock", "law.sqlite", "law.sqlite.sha256"]

@pytest.mark.parametrize("failure", ["cut_after_half", "stall", "trickle", "http_500", "redirect_to_http",
                                     "disk_full_on_write", "disk_full_on_decompress", "replace_raises"])
def test_any_failure_leaves_the_old_store_served(data_dir, published, failure, monkeypatch):
    # "trickle": the body arrives one byte at a time, each well inside the socket timeout, and never ends
    old, _ = published(snapshot_date="2026-12-07"); inst.install_store(old, data_dir)
    before = (data_dir / "law.sqlite").read_bytes()
    held = store_mod.current(); found = held.search("rechtspersoonlijkheid", on=date(2026, 12, 7))   # a reader opened before the failure
    new, transport = published(snapshot_date="2026-12-14"); transport.fail(failure, monkeypatch)
    monkeypatch.setattr(inst, "DOWNLOAD_TIMEOUT_S", 0.5); started = time.monotonic()
    with pytest.raises(inst.InstallError):
        inst.install_store(new, data_dir)
    assert time.monotonic() - started < 5                                  # the deadline ends a download that only trickles
    assert (data_dir / "law.sqlite").read_bytes() == before
    assert held.search("rechtspersoonlijkheid", on=date(2026, 12, 7)) == found and found  # the reader that was open keeps answering
    assert store_mod.current().info.snapshot_date == "2026-12-07"
    store_mod.reset(); assert store_mod.current().info.snapshot_date == "2026-12-07"      # and after a restart

def test_the_first_install_makes_the_data_folder(tmp_path, published):
    rel, _ = published(); fresh = tmp_path / "not" / "there" / "yet"
    assert "installed the snapshot of 2026-12-14" in inst.install_store(rel, fresh)
    assert inst.installed(fresh).built_at == rel.manifest["built_at"]

def test_what_a_killed_install_left_is_removed_by_the_next(data_dir, published, monkeypatch):
    left = data_dir / (inst.STAGING_PREFIX + "killed"); left.mkdir(parents=True); (left / "law.sqlite").write_bytes(b"x" * 4096)
    other = data_dir / "not-ours"; other.mkdir()
    rel, transport = published(); transport.fail("http_500", monkeypatch)
    with pytest.raises(inst.InstallError):
        inst.install_store(rel, data_dir)                                  # removed even when this install fails later
    assert not left.exists() and other.exists()

def test_failed_digest_rename_still_protects_the_served_store(data_dir, published, server_process, monkeypatch):
    old, _ = published(snapshot_date="2026-12-14")
    new, _ = published(snapshot_date="2026-12-21")
    replace = os.replace

    def fail_digest(src, dst):
        if dst == data_dir / inst.DIGEST_NAME:
            raise OSError(errno.ENOSPC, "no space")
        replace(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", fail_digest)
        assert "digest could not be saved" in inst.install_store(new, data_dir)
    assert not (data_dir / inst.DIGEST_NAME).exists()
    server = server_process(data_dir)
    assert "snapshot 2026-12-21" in server.call("law_info")
    with pytest.raises(inst.InstallError, match="not newer"):
        inst.install_store(old, data_dir)
    assert "snapshot 2026-12-21" in server.call("law_info")
    inst.install_store(new, data_dir)
    assert inst.installed(data_dir, deep=True).built_at == new.manifest["built_at"]


def test_a_damaged_store_with_readable_identity_allows_repair_but_no_rollback(data_dir, published, damage):
    new, _ = published(snapshot_date="2026-12-21")
    inst.install_store(new, data_dir)
    damage(data_dir / "law.sqlite")
    assert inst.installed(data_dir) is None
    old, _ = published(snapshot_date="2026-12-14")
    with pytest.raises(inst.InstallError, match="not newer"):
        inst.install_store(old, data_dir)
    inst.install_store(new, data_dir)
    assert inst.installed(data_dir, deep=True).built_at == new.manifest["built_at"]


def test_what_is_installed_is_what_the_file_says_after_a_restart(data_dir, published):
    a, _ = published(snapshot_date="2026-12-07"); inst.install_store(a, data_dir)
    b, _ = published(snapshot_date="2026-12-14"); inst.install_store(b, data_dir)
    store_mod.reset()
    assert (inst.installed(data_dir).built_at, store_mod.current().info.built_at) == (b.manifest["built_at"],) * 2

def test_not_enough_free_space_is_refused_before_downloading(data_dir, published, monkeypatch):
    rel, transport = published(); monkeypatch.setattr(shutil, "disk_usage", lambda p: (10**12, 10**12, 1024))
    with pytest.raises(inst.InstallError, match="free space"):
        inst.install_store(rel, data_dir)
    assert transport.asset_requests == 0

def test_an_older_snapshot_is_not_installed_over_a_newer_one(data_dir, published):
    new, _ = published(snapshot_date="2026-12-14"); inst.install_store(new, data_dir)
    old, _ = published(snapshot_date="2026-12-07")
    with pytest.raises(inst.InstallError, match="not newer"):
        inst.install_store(old, data_dir)

def test_two_releases_of_one_day_install_only_forwards(data_dir, published):
    first, _ = published(snapshot_date="2026-12-14", built_at="2026-12-14T03:10:00Z")
    fixed, _ = published(snapshot_date="2026-12-14", built_at="2026-12-14T09:40:00Z", marker="NIEUWE TEKST")
    inst.install_store(fixed, data_dir)                      # the other process got there first
    with pytest.raises(inst.InstallError, match="not newer"):
        inst.install_store(first, data_dir)
    assert inst.installed(data_dir).built_at == "2026-12-14T09:40:00Z"

def test_an_installed_store_that_cannot_be_read_is_not_replaced(data_dir, published, monkeypatch):
    new, _ = published(snapshot_date="2026-12-21"); inst.install_store(new, data_dir)
    before = (data_dir / "law.sqlite").read_bytes()
    old, _ = published(snapshot_date="2026-12-14")
    real = schema.check_store
    def flaky(path, **kw):                                   # reading the installed file fails; the staged file reads fine
        if Path(path) == data_dir / "law.sqlite": raise schema.StoreUnreadable("Input/output error")
        return real(path, **kw)
    monkeypatch.setattr(schema, "check_store", flaky)
    with pytest.raises(inst.InstallError, match="could not read the installed store"):
        inst.install_store(old, data_dir)
    assert (data_dir / "law.sqlite").read_bytes() == before

def test_a_release_built_later_for_an_earlier_day_is_not_installed(data_dir, published):
    now, _ = published(snapshot_date="2026-12-21", built_at="2026-12-21T03:00:05Z"); inst.install_store(now, data_dir)
    back, _ = published(snapshot_date="2026-12-14", built_at="2026-12-22T10:00:00Z")          # the latest release from here on
    with pytest.raises(inst.InstallError, match="earlier day"):
        inst.install_store(back, data_dir)
    assert inst.installed(data_dir).snapshot_date == "2026-12-21" and "earlier day" in inst.update({}, data_dir)
    assert inst.installed(data_dir).snapshot_date == "2026-12-21"

def test_a_newer_store_of_an_older_schema_is_not_replaced_by_a_release_fetched_before_it(data_dir, published):
    mine, slow = published(snapshot_date="2026-12-16", built_at="2026-12-16T10:00:00Z")      # resolved by this specialist
    slow.before_download(lambda: replace_store(data_dir, snapshot_date="2026-12-21", built_at="2026-12-21T03:00:05Z", schema_version=0, digest=True))
    #   meanwhile a process of the previous specialist installs a later snapshot, in its older schema. `digest=True`: the helper leaves the
    #   digest file beside the store, as an install does; without it the store would read as damaged, which other tests cover
    with pytest.raises(inst.InstallError, match="not newer than the installed snapshot"):
        inst.install_store(mine, data_dir)
    assert schema.identity(data_dir / "law.sqlite") == (0, "2026-12-21", "2026-12-21T03:00:05Z")
    newer, _ = published(snapshot_date="2026-12-28", built_at="2026-12-28T03:00:05Z"); inst.install_store(newer, data_dir)
    assert inst.installed(data_dir).snapshot_date == "2026-12-28"                             # an older schema is replaced by something newer

def test_an_older_specialist_does_not_replace_a_store_written_for_a_newer_one(data_dir, published):
    mine, slow = published(snapshot_date="2026-12-14")                 # resolved by a process of this, older, specialist
    slow.before_download(lambda: replace_store(data_dir, snapshot_date="2026-12-21", schema_version=2, digest=True))   # an upgraded process installs meanwhile
    with pytest.raises(inst.InstallError, match="newer version of the specialist"):
        inst.install_store(mine, data_dir)
    assert stored_meta(data_dir, "schema_version") == "2"              # helper: reads one meta value of the installed file
    before = (data_dir / "law.sqlite").read_bytes()
    assert "newer version of the specialist" in inst.setup({}, data_dir) and (data_dir / "law.sqlite").read_bytes() == before

def test_the_staged_file_is_synced_before_the_rename_and_the_folder_after(data_dir, published, monkeypatch):
    order = []
    real_fsync, real_replace = os.fsync, os.replace
    monkeypatch.setattr(os, "fsync", lambda fd: (order.append("fsync:" + kind_of(fd)), real_fsync(fd))[1])   # helper: "file" or "dir"
    monkeypatch.setattr(os, "replace", lambda a, b: (order.append("replace:" + Path(b).name), real_replace(a, b))[1])
    rel, _ = published(); inst.install_store(rel, data_dir)
    assert order.index("fsync:file") < order.index("replace:law.sqlite") < order.index("replace:law.sqlite.sha256")
    assert order[-1] == "fsync:dir" and order.count("replace:law.sqlite") == 1

def test_a_second_install_at_the_same_time_is_refused(data_dir, published):
    rel, transport = published(snapshot_date="2026-12-14")
    with holding_install_lock(data_dir):                    # helper: another process holds the flock
        with pytest.raises(inst.InstallError, match="another install is running"):
            inst.install_store(rel, data_dir)
    assert transport.asset_requests == 0

def test_the_age_check_uses_what_is_installed_at_commit_time(data_dir, published):
    base, _ = published(snapshot_date="2026-12-07"); inst.install_store(base, data_dir)
    older, slow = published(snapshot_date="2026-12-14")
    slow.before_download(lambda: replace_store(data_dir, snapshot_date="2026-12-21", digest=True))   # a newer store appears meanwhile
    with pytest.raises(inst.InstallError, match="not newer"):
        inst.install_store(older, data_dir)
    assert inst.installed(data_dir).snapshot_date == "2026-12-21"

def test_the_open_store_is_replaced_for_the_next_call(data_dir, published):
    a, _ = published(snapshot_date="2026-12-07"); inst.install_store(a, data_dir)
    assert store_mod.current().info.snapshot_date == "2026-12-07"
    b, _ = published(snapshot_date="2026-12-14"); inst.install_store(b, data_dir)
    assert store_mod.current().info.snapshot_date == "2026-12-14"

def test_another_server_process_serves_the_new_store_at_its_next_call(data_dir, published, server_process):
    a, _ = published(snapshot_date="2026-12-07"); inst.install_store(a, data_dir)
    other = server_process(data_dir)                         # helper: starts law_server.py as a child, talks over its stdin
    assert "snapshot 2026-12-07" in other.call("law_info")
    b, _ = published(snapshot_date="2026-12-14"); inst.install_store(b, data_dir)
    assert "snapshot 2026-12-14" in other.call("law_info")

def test_setup_keeps_a_sound_store_without_network_and_replaces_a_damaged_one(data_dir, published, latest, no_network):
    rel, _ = published(); inst.install_store(rel, data_dir)
    with no_network():
        assert "kept" in inst.setup({}, data_dir)
    (data_dir / "law.sqlite").write_bytes(b"damaged"); latest(rel)
    assert "installed the snapshot of 2026-12-14" in inst.setup({}, data_dir)
    conn = sqlite3.connect(data_dir / "law.sqlite"); conn.execute("UPDATE unit SET text = text || ' ' WHERE id = (SELECT min(id) FROM unit)"); conn.commit(); conn.close()   # nothing any SQLite notices
    assert inst.installed(data_dir) is not None                            # the quick look still calls it sound
    assert inst.installed(data_dir, deep=True) is None                     # the harder look does not
    assert "up to date" in inst.update({}, data_dir)                       # the plain report takes the quick look
    assert "installed the snapshot of 2026-12-14" in inst.update({"install": True}, data_dir)   # asked to install, update repairs it
    assert store_mod.current().search("rechtspersoonlijkheid", on=date(2026, 12, 14))
    conn = sqlite3.connect(data_dir / "law.sqlite"); conn.execute("UPDATE unit SET text = text || ' ' WHERE id = (SELECT min(id) FROM unit)"); conn.commit(); conn.close()   # nothing any SQLite notices
    assert "installed the snapshot of 2026-12-14" in inst.setup({}, data_dir)   # and so does setup, with the very same snapshot
    assert store_mod.current().search("rechtspersoonlijkheid", on=date(2026, 12, 14))

def test_the_harder_look_takes_any_changed_byte_and_a_missing_digest_for_damage(data_dir, published, latest):
    rel, _ = published(); inst.install_store(rel, data_dir); latest(rel)
    assert inst.installed(data_dir, deep=True) is not None
    conn = sqlite3.connect(data_dir / "law.sqlite")                        # one provision's text changed, nothing SQLite would notice
    conn.execute("UPDATE unit SET text = text || ' ' WHERE id = (SELECT min(id) FROM unit)"); conn.commit(); conn.close()
    assert inst.installed(data_dir, deep=True) is None
    assert "installed the snapshot of 2026-12-14" in inst.setup({}, data_dir) and inst.installed(data_dir, deep=True) is not None
    (data_dir / inst.DIGEST_NAME).unlink()                                 # as after a crash between the two renames
    assert inst.installed(data_dir) is not None and inst.installed(data_dir, deep=True) is None
    assert "installed the snapshot of 2026-12-14" in inst.setup({}, data_dir) and inst.installed(data_dir, deep=True) is not None
    (data_dir / inst.DIGEST_NAME).write_text("0" * 64)                     # a digest file that names something else
    assert inst.installed(data_dir, deep=True) is None

def test_a_store_that_calls_itself_newer_is_kept_only_when_it_is_as_installed(data_dir, published, latest):
    rel, _ = published(); inst.install_store(rel, data_dir); latest(rel)
    conn = sqlite3.connect(data_dir / "law.sqlite")                        # one changed character, as a storage fault could leave it
    conn.execute("UPDATE meta SET value = '3' WHERE key = 'schema_version'"); conn.commit(); conn.close()
    assert "installed the snapshot of 2026-12-14" in inst.setup({}, data_dir)          # not as installed: damage, and repaired
    newer = build_store(data_dir, schema_version=2)                        # helper: a store of a later schema, written where the store lives
    (data_dir / inst.DIGEST_NAME).write_text(hashlib.sha256(newer.read_bytes()).hexdigest())   # as its own installer left it
    with pytest.raises(StoreNewer):
        inst.installed(data_dir, deep=True)
    before = newer.read_bytes()
    assert "newer version of the specialist" in inst.setup({}, data_dir) and (data_dir / "law.sqlite").read_bytes() == before

def test_the_harder_look_waits_for_no_install_and_says_one_is_running(data_dir, published, latest):
    rel, _ = published(); inst.install_store(rel, data_dir); latest(rel)
    with holding_install_lock(data_dir):                                   # helper: another process holds the flock
        assert inst.installed(data_dir) is not None                        # the quick look takes no lock
        with pytest.raises(inst.InstallError, match="another install is running"):
            inst.installed(data_dir, deep=True)
        assert "another install is running" in inst.setup({}, data_dir)

def test_update_reports_and_installs_only_when_asked(data_dir, published, latest):
    a, _ = published(snapshot_date="2026-12-07"); inst.install_store(a, data_dir); latest(published(snapshot_date="2026-12-14")[0])
    assert "a newer snapshot is published: 2026-12-14" in inst.update({}, data_dir)
    assert store_mod.current().info.snapshot_date == "2026-12-07"
    assert "installed the snapshot of 2026-12-14" in inst.update({"install": True}, data_dir)
    assert "up to date" in inst.update({"install": True}, data_dir)

def test_update_says_plainly_when_the_release_cannot_be_read(data_dir, published, latest):
    a, _ = published(); inst.install_store(a, data_dir); latest(OSError("no route"))
    assert "could not check for a newer snapshot" in inst.update({"install": True}, data_dir)


@pytest.mark.parametrize("field, value, label", [
    ("built_at", "2026-12-14T03:00:00.500Z", "build time"),
    ("built_at", "2026-12-14T03:00:00+00:00", "build time"),
    ("built_at", "2026-12-14", "build time"),
    ("snapshot_date", "20261214", "snapshot date"),
    ("snapshot_date", "2026-02-30", "snapshot date"),
])
def test_malformed_release_dates_are_refused_before_comparison(data_dir, published, latest, field, value, label):
    replace_store(data_dir, digest=True)
    before = (data_dir / "law.sqlite").read_bytes()
    rel, transport = published(manifest_overrides={field: value})
    latest(rel)
    message = f"release {rel.tag} has a malformed {label}"
    with pytest.raises(inst.InstallError) as error:
        inst.install_store(rel, data_dir)
    assert str(error.value) == message
    assert message in inst.update({}, data_dir)
    assert message in inst.update({"install": True}, data_dir)
    assert transport.asset_requests == 0
    assert (data_dir / "law.sqlite").read_bytes() == before


def test_installed_fractional_build_time_counts_as_damage(data_dir, published, latest):
    replace_store(data_dir, built_at="2026-12-14T03:00:00.500Z", digest=True)
    rel, _ = published()
    latest(rel)
    assert "no sound store is installed" in inst.update({}, data_dir)
    assert "installed the snapshot of 2026-12-14" in inst.update({"install": True}, data_dir)
    assert inst.installed(data_dir, deep=True).built_at == "2026-12-14T03:00:00Z"


@pytest.mark.parametrize("version", [0, schema.SCHEMA_VERSION])
def test_an_unreadable_build_time_allows_an_older_release(data_dir, published, version):
    replace_store(data_dir, snapshot_date="2026-12-21", built_at="2026-12-21", schema_version=version, digest=True)
    rel, _ = published()
    assert inst.install_store(rel, data_dir) == "installed the snapshot of 2026-12-14"
    assert inst.installed(data_dir, deep=True).built_at == rel.manifest["built_at"]


@pytest.mark.parametrize("field", ["snapshot_date", "schema_version"])
def test_a_readable_build_time_still_protects_incomplete_metadata(data_dir, published, field):
    replace_store(data_dir, snapshot_date="2026-12-21", digest=True)
    with closing(sqlite3.connect(data_dir / "law.sqlite")) as db:
        db.execute("DELETE FROM meta WHERE key=?", (field,))
        db.commit()
    old, _ = published(snapshot_date="2026-12-14")
    with pytest.raises(inst.InstallError, match="not newer"):
        inst.install_store(old, data_dir)


def test_invalid_utf8_snapshot_date_does_not_allow_rollback(data_dir, published, monkeypatch):
    old, _ = published(snapshot_date="2026-12-14")
    new, _ = published(snapshot_date="2026-12-21")
    inst.install_store(old, data_dir)
    path = data_dir / "law.sqlite"
    replace = os.replace

    def interrupt_after_store(src, dst):
        replace(src, dst)
        if dst == path:
            raise SystemExit

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", interrupt_after_store)
        with pytest.raises(SystemExit):
            inst.install_store(new, data_dir)
    with closing(sqlite3.connect(path)) as db:
        db.execute("UPDATE meta SET value=CAST(x'ff' || substr(value, 2) AS TEXT) WHERE key='snapshot_date'")
        db.commit()
        assert db.execute("SELECT value FROM meta WHERE key='built_at'").fetchone()[0] == new.manifest["built_at"]
    with pytest.raises(inst.InstallError, match="not newer"):
        inst.install_store(old, data_dir)


def test_corrupt_meta_index_does_not_allow_rollback(data_dir, published, monkeypatch):
    old, _ = published(snapshot_date="2026-12-14")
    new, _ = published(snapshot_date="2026-12-21")
    inst.install_store(old, data_dir)
    path = data_dir / "law.sqlite"
    replace = os.replace

    def interrupt_after_store(src, dst):
        replace(src, dst)
        if dst == path:
            raise SystemExit

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", interrupt_after_store)
        with pytest.raises(SystemExit):
            inst.install_store(new, data_dir)
    with closing(sqlite3.connect(path)) as db:
        page = db.execute("SELECT rootpage FROM sqlite_master WHERE name='sqlite_autoindex_meta_1'").fetchone()[0]
        size = db.execute("PRAGMA page_size").fetchone()[0]
    with path.open("r+b") as f:
        f.seek((page - 1) * size)
        contents = f.read(size)
        offset = contents.index(b"inventory_date")
        f.seek((page - 1) * size + offset)
        f.write(bytes([contents[offset] ^ 8]))
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT value FROM meta NOT INDEXED WHERE key='built_at'").fetchone()[0] == new.manifest["built_at"]
        assert db.execute("SELECT value FROM meta WHERE key='built_at'").fetchone() is None
    with pytest.raises(inst.InstallError, match="not newer"):
        inst.install_store(old, data_dir)


@pytest.mark.parametrize("later", [False, True])
def test_damaged_future_snapshot_date_allows_repair_or_replacement(data_dir, published, damage, later):
    release, _ = published(snapshot_date="2026-12-14")
    inst.install_store(release, data_dir)
    path = data_dir / "law.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.execute("UPDATE meta SET value='9999-12-31' WHERE key='snapshot_date'")
        db.commit()
    damage(path)
    if later:
        release, _ = published(snapshot_date="2026-12-21")
    inst.install_store(release, data_dir)
    assert inst.installed(data_dir, deep=True).built_at == release.manifest["built_at"]


def test_installed_compact_date_counts_as_damage(data_dir, published, latest):
    replace_store(data_dir, snapshot_date="20261214", built_at="2026-12-14T03:00:00Z", digest=True)
    latest(published()[0])
    assert inst.setup({}, data_dir) == "installed the snapshot of 2026-12-14"


def test_cleanup_failure_warns_after_install(data_dir, published, latest, monkeypatch):

    replace_store(data_dir, snapshot_date="2026-12-07", digest=True)
    rel, _ = published()
    latest(rel)
    real_unlink = os.unlink

    def fail_asset(path, **kwargs):
        if Path(path).name == inst.ASSET_NAME:
            raise OSError(errno.EIO, "Input/output error")
        return real_unlink(path, **kwargs)

    monkeypatch.setattr(os, "unlink", fail_asset)
    result = inst.update({"install": True}, data_dir)
    assert result.startswith("installed the snapshot of 2026-12-14; the staging folder could not be removed")
    assert "Input/output error" in result
    assert (data_dir / inst.DIGEST_NAME).read_text().strip() == rel.manifest["store_sha256"]
    assert inst.installed(data_dir, deep=True).snapshot_date == "2026-12-14"


def test_install_refuses_noncanonical_withdrawal(data_dir, published):
    current, _ = published()
    inst.install_store(current, data_dir)
    path = data_dir / "law.sqlite"
    before = path.read_bytes()
    release, _ = published(snapshot_date="2026-12-31", alike=[("BWBR0049677", "Regeling", "regeling")],
                           ended_on={"BWBR0049677": "20261230"})
    with pytest.raises(inst.InstallError, match="ended_on"):
        inst.install_store(release, data_dir)
    assert path.read_bytes() == before
    assert (data_dir / inst.DIGEST_NAME).read_text().strip() == current.manifest["store_sha256"]


@pytest.mark.parametrize("action", [inst.setup, inst.update])
@pytest.mark.parametrize("setting", ["", "  \t"])
def test_blank_plugin_setting_uses_default_repository(data_dir, monkeypatch, action, setting):
    config = json.loads((Path(inst.__file__).parents[1] / ".mcp.json").read_text())
    for key, value in config["mcpServers"]["law"]["env"].items():
        assert value == "${" + key + ":-}"
        monkeypatch.setenv(key, setting)
    requests = []

    def offline(request, timeout):
        requests.append(request.full_url)
        raise OSError("offline")

    monkeypatch.setattr(inst, "_urlopen", offline)
    action({}, data_dir)
    assert requests == [f"https://api.github.com/repos/{inst.DEFAULT_REPO}/releases/latest"]
