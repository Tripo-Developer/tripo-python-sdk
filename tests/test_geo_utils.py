"""Tests for tripo3d.geo_utils, including environments without aiohttp."""

import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

import tripo3d
from tripo3d import geo_utils

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def reset_geo_detector(monkeypatch):
    """Reset GeoDetector cache and env var per test."""
    monkeypatch.setattr(geo_utils.GeoDetector, "_is_china_mainland", None)
    monkeypatch.setattr(geo_utils.GeoDetector, "_detection_attempted", False)
    monkeypatch.setattr(geo_utils, "_IS_CHINA_MAINLAND", None)
    monkeypatch.delenv("TRIPO_DISABLE_GEO_DETECTION", raising=False)


def test_import_geo_utils_without_aiohttp_subprocess():
    script = (
        "import asyncio, sys\n"
        "sys.modules['aiohttp'] = None\n"
        "from tripo3d import geo_utils\n"
        "if geo_utils.aiohttp is not None:\n"
        "    raise RuntimeError(f'expected aiohttp=None, got {geo_utils.aiohttp!r}')\n"
        "res = asyncio.run(geo_utils.GeoDetector._detect_via_api(1.0))\n"
        "if res is not None:\n"
        "    raise RuntimeError(f'expected _detect_via_api()=None, got {res!r}')\n"
    )
    env = {**os.environ}
    env.pop("TRIPO_DISABLE_GEO_DETECTION", None)
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        env=env,
        timeout=15,
    )
    if proc.returncode != 0:
        pytest.fail(f"subprocess failed ({proc.returncode}): {proc.stderr}")


def test_import_tripo3d_background_skips_dns_without_aiohttp_subprocess():
    script = (
        "import socket, sys\n"
        "sys.modules['aiohttp'] = None\n"
        "calls = []\n"
        "def fail_getaddrinfo(*args, **kwargs):\n"
        "    calls.append(args)\n"
        "    raise RuntimeError(f'unexpected DNS lookup: {args}')\n"
        "socket.getaddrinfo = fail_getaddrinfo\n"
        "import tripo3d\n"
        "tripo3d._detection_thread.join(timeout=5)\n"
        "if tripo3d._detection_thread.is_alive():\n"
        "    raise RuntimeError('background detection thread did not exit')\n"
        "if calls:\n"
        "    raise RuntimeError(f'DNS lookups occurred: {calls}')\n"
    )
    env = {**os.environ}
    env.pop("TRIPO_DISABLE_GEO_DETECTION", None)
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        env=env,
        timeout=15,
    )
    if proc.returncode != 0:
        pytest.fail(f"subprocess failed ({proc.returncode}): {proc.stderr}")


def test_detect_location_background_noop_without_aiohttp(
    monkeypatch, reset_geo_detector
):
    monkeypatch.setattr(geo_utils, "aiohttp", None)
    called = []

    def record_detect(*args, **kwargs):
        called.append((args, kwargs))
        return False

    monkeypatch.setattr(geo_utils, "detect_china_mainland_sync", record_detect)
    tripo3d._detect_location_background()
    assert called == []
    assert geo_utils.get_china_mainland_status() is None


@pytest.mark.asyncio
async def test_detect_via_api_returns_none_without_aiohttp(
    monkeypatch, reset_geo_detector
):
    monkeypatch.setattr(geo_utils, "aiohttp", None)
    assert await geo_utils.GeoDetector._detect_via_api(timeout=1.0) is None


@pytest.mark.asyncio
async def test_detect_location_falls_back_to_dns_outside_china(
    monkeypatch, reset_geo_detector
):
    monkeypatch.setattr(geo_utils, "aiohttp", None)

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if host in (
            "google.com",
            "facebook.com",
            "twitter.com",
            "baidu.com",
            "qq.com",
            "taobao.com",
        ):
            return [
                (
                    socket.AF_INET,
                    socket.SOCK_STREAM,
                    socket.IPPROTO_TCP,
                    "",
                    ("93.184.216.34", 80),
                )
            ]
        raise socket.gaierror("unknown host")

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)

    result = await geo_utils.GeoDetector.detect_location(timeout=1.0)
    assert result is False
    assert geo_utils.GeoDetector.is_china_mainland() is False


@pytest.mark.asyncio
async def test_detect_location_falls_back_to_dns_in_china(
    monkeypatch, reset_geo_detector
):
    monkeypatch.setattr(geo_utils, "aiohttp", None)

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if host in ("baidu.com", "qq.com", "taobao.com"):
            return [
                (
                    socket.AF_INET,
                    socket.SOCK_STREAM,
                    socket.IPPROTO_TCP,
                    "",
                    ("110.242.68.66", 80),
                )
            ]
        raise socket.gaierror("blocked")

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)

    result = await geo_utils.GeoDetector.detect_location(timeout=1.0)
    assert result is True
    assert geo_utils.GeoDetector.is_china_mainland() is True


def test_detect_china_mainland_sync_without_aiohttp(monkeypatch, reset_geo_detector):
    monkeypatch.setattr(geo_utils, "aiohttp", None)

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if host in ("google.com", "facebook.com", "twitter.com"):
            return [
                (
                    socket.AF_INET,
                    socket.SOCK_STREAM,
                    socket.IPPROTO_TCP,
                    "",
                    ("142.250.190.46", 80),
                )
            ]
        raise socket.gaierror("blocked")

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)

    assert geo_utils.detect_china_mainland_sync(timeout=1.0) is False
