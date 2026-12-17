import hashlib
import http.client
import io
import time
from datetime import date
from pathlib import Path

import pytest
from lawcore import bwbxml, official as o, versions

FIX = Path(__file__).parent / "fixtures"


def fake_response(status, body, content_length=None):
    def open_response(request, timeout):
        response = io.BytesIO(body)
        response.status = status
        response.headers = {"Content-Length": str(len(body) if content_length is None else content_length)}
        return response
    return open_response


def raising(error):
    def open_response(request, timeout):
        raise error
    return open_response


def slow_response(seconds):
    def open_response(request, timeout):
        time.sleep(timeout + 0.05)
        return fake_response(200, b"x")(request, timeout)
    return open_response


def a_version(label, **kwargs):
    return versions.Version(label, date.min, date.max, date.min, date.max,
                            kwargs.get("listed_sha512", ""), kwargs.get("listed_size", 0),
                            "2022-01-01", kwargs.get("has_xml", True), False)


@pytest.mark.parametrize("bad", ["", "bwbr0003045", "BWBR00030456", "BWBR", "BWBR0003045/../x", "Voorbeeld Holding", "2025-03-01", "BWBR0003045?x=1"])
def test_only_a_regulation_id_makes_a_manifest_url(bad):
    with pytest.raises(ValueError):
        o.manifest_url(bad)


@pytest.mark.parametrize("bad", ["2025-03-01", "2025-01-01_0/../..", "latest", "2025-01-01_0?d=2025-03-01", ""])
def test_only_a_version_label_makes_a_version_url(bad):
    with pytest.raises(ValueError):
        o.version_url("BWBR0003045", bad)


def test_urls():
    assert o.manifest_url("BWBW5113").endswith("/bwb/BWBW5113/manifest.xml")
    assert o.manifest_url("BWBR0003045") == "https://repository.officiele-overheidspublicaties.nl/bwb/BWBR0003045/manifest.xml"
    assert o.version_url("BWBR0003045", "2026-07-01_0") == ("https://repository.officiele-overheidspublicaties.nl/bwb/"
        "BWBR0003045/2026-07-01_0/xml/BWBR0003045_2026-07-01_0.xml")


def listed(manifest_name, label):
    _, vs = versions.parse_manifest((FIX / manifest_name).read_bytes())
    return next(x for x in vs if x.label == label)


def test_a_recent_real_text_hashes_to_its_listed_digest():
    data = (FIX / "modern_small.xml").read_bytes(); v = listed("manifest_modern_small.xml", "2022-07-27_0")
    assert (len(data), v.listed_size, v.digest_usable) == (10201, 10201, True)
    t = o.accept(data, v); assert t.digest_checked is True and t.sha512 == v.listed_sha512 == hashlib.sha512(data).hexdigest()
    with pytest.raises(o.OfficialError, match="digest"):
        o.accept(data + b" ", v)


def test_an_old_real_text_does_not_hash_to_its_listed_digest_and_is_accepted_unchecked():
    data = (FIX / "policy_rule.xml").read_bytes(); v = listed("manifest_retroactive.xml", "2012-01-01_1")
    assert (len(data), v.listed_size, v.digest_usable) == (106500, 10090, False)
    t = o.accept(data, v); assert t.digest_checked is False and t.sha512 == hashlib.sha512(data).hexdigest() != v.listed_sha512
    assert bwbxml.parse_toestand(t.data, bwb_id="BWBR0031268", version_date="2012-01-01").units


def test_fetch_version_applies_the_same_rule(monkeypatch):
    body = (FIX / "modern_small.xml").read_bytes(); v = listed("manifest_modern_small.xml", "2022-07-27_0")
    monkeypatch.setattr(o, "_urlopen", fake_response(200, body))
    assert o.fetch_version("BWBR0046971", v).digest_checked is True
    monkeypatch.setattr(o, "_urlopen", fake_response(200, body[:-1] + b"?"))
    with pytest.raises(o.OfficialError, match="digest"):
        o.fetch_version("BWBR0046971", v)


def test_a_body_that_is_not_as_long_as_announced_is_refused(monkeypatch):
    body = (FIX / "policy_rule.xml").read_bytes(); v = listed("manifest_retroactive.xml", "2012-01-01_1")
    monkeypatch.setattr(o, "_urlopen", fake_response(200, body[:50000], content_length=len(body)))
    with pytest.raises(o.OfficialError, match="length"):
        o.fetch_version("BWBR0031268", v)


def test_a_version_without_xml_is_not_fetched(monkeypatch):
    monkeypatch.setattr(o, "_urlopen", raising(AssertionError("no request expected")))
    with pytest.raises(o.OfficialError, match="no text"):
        o.fetch_version("BWBR0003045", a_version("2026-07-01_0", has_xml=False, listed_sha512="", listed_size=0))


@pytest.mark.parametrize("response", [fake_response(503, b"<html>"), fake_response(200, b"x" * (8 * 1024 * 1024 + 1)),
                                      raising(TimeoutError()), raising(OSError("no route")), slow_response(seconds=30)])
def test_failures_are_official_errors_within_the_timeout(monkeypatch, response):
    monkeypatch.setattr(o, "_urlopen", response); monkeypatch.setattr(o, "MANIFEST_TIMEOUT_S", 0.2)
    t = time.monotonic()
    with pytest.raises(o.OfficialError):
        o.fetch_manifest("BWBR0003045")
    assert time.monotonic() - t < 2


@pytest.mark.parametrize("error", [ValueError("malformed redirect"), http.client.IncompleteRead(b"partial")])
def test_transport_exceptions_are_official_errors(monkeypatch, error):
    monkeypatch.setattr(o, "_urlopen", raising(error))
    with pytest.raises(o.OfficialError):
        o.fetch_manifest("BWBR0003045")
