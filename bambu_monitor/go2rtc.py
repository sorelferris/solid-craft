"""Resolve go2rtc for live view, installing a verified release on demand."""

import fcntl
from hashlib import sha256
from http.client import HTTPException
import os
from pathlib import Path
import platform
import re
from shutil import copyfileobj, which
from subprocess import DEVNULL, TimeoutExpired, run
from tarfile import TarError, open as open_archive
from tempfile import TemporaryDirectory, TemporaryFile
from threading import Event
from time import monotonic, sleep
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


RELEASE = "v1.10.0"
RELEASE_URL = f"https://github.com/AlexxIT/go2rtc/releases/download/{RELEASE}"
# Release-asset sizes and SHA-256 digests from the official GitHub release metadata.
ASSETS = {
    ("linux", "amd64"): (8188212, "345d02a82ccd36028d98ef821cdc50cedabe919710c0d7506a86ed0e397d179b"),
    ("linux", "arm64"): (7346742, "8951fda217fd637969b9936c8fc49ab2392e87fea6979b2ee99b755a70a8399d"),
    ("darwin", "amd64"): (8336353, "a3beaa83b66c66f53e8558e345928486bc44c211723be4933db7606d36480d59"),
    ("darwin", "arm64"): (7648256, "637090072bef360f373de716e5db8764f609282b871e2efaf942d2e5504fac2b"),
}
ARCHITECTURES = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}
CHUNK_SIZE = 128 * 1024
DOWNLOAD_TIMEOUT = 90


class Go2RTCError(Exception):
    """No compatible go2rtc executable could be resolved."""


def _check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise Go2RTCError("已取消安装 go2rtc")


def _compatible(path):
    if not path.is_file() or not os.access(path, os.X_OK):
        return False
    try:
        completed = run([str(path), "-version"], stdin=DEVNULL, capture_output=True, timeout=2)
    except (OSError, TimeoutExpired):
        return False
    version = re.search(rb"go2rtc version v?(\d+)\.(\d+)", completed.stdout)
    return completed.returncode == 0 and version is not None and tuple(map(int, version.groups())) >= (1, 10)


def _cache_root(system):
    xdg = Path(os.environ.get("XDG_CACHE_HOME", ""))
    if xdg.is_absolute():
        return xdg
    return Path.home() / ("Library/Caches" if system == "darwin" else ".cache")


def _lock_install(lock, cancel):
    deadline = monotonic() + DOWNLOAD_TIMEOUT + 10
    while True:
        _check_cancel(cancel)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if monotonic() >= deadline:
                raise Go2RTCError("等待其他 go2rtc 安装任务超时，请按 v 重试") from None
            if cancel is None:
                sleep(0.1)
            else:
                cancel.wait(0.1)


def _download(output, asset_name, expected_size, expected_digest, cancel):
    _check_cancel(cancel)
    request = Request(f"{RELEASE_URL}/{asset_name}", headers={"User-Agent": "bambu-status"})
    digest = sha256()
    received = 0
    deadline = monotonic() + DOWNLOAD_TIMEOUT
    try:
        with urlopen(request, timeout=12) as response:
            while True:
                _check_cancel(cancel)
                if monotonic() >= deadline:
                    raise Go2RTCError("下载 go2rtc 超时，请检查 GitHub 连接后重试")
                chunk = response.read1(CHUNK_SIZE)
                if not chunk:
                    break
                received += len(chunk)
                if received > expected_size:
                    raise Go2RTCError("go2rtc 下载校验失败：文件大小不匹配")
                digest.update(chunk)
                output.write(chunk)
    except HTTPError as exc:
        raise Go2RTCError(f"下载 go2rtc 失败（HTTP {exc.code}），请检查 GitHub 连接") from None
    except URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            raise Go2RTCError("下载 go2rtc 超时，请检查 GitHub 连接后重试") from None
        raise Go2RTCError("无法连接 GitHub 下载 go2rtc，请检查网络后重试") from None
    except TimeoutError:
        raise Go2RTCError("下载 go2rtc 超时，请检查 GitHub 连接后重试") from None
    except HTTPException:
        raise Go2RTCError("下载 go2rtc 时连接中断，请按 v 重试") from None
    _check_cancel(cancel)
    if received != expected_size:
        raise Go2RTCError("go2rtc 下载校验失败：文件大小不匹配")
    if digest.hexdigest() != expected_digest:
        raise Go2RTCError("go2rtc 下载校验失败：SHA-256 不匹配")


def _extract(archive_file, asset_stem, destination):
    try:
        archive_file.seek(0)
        with open_archive(fileobj=archive_file, mode="r:gz") as archive:
            for member in archive:
                if member.isfile() and Path(member.name).name in ("go2rtc", asset_stem):
                    with archive.extractfile(member) as source, destination.open("wb") as output:
                        copyfileobj(source, output)
                    return
    except (TarError, EOFError):
        raise Go2RTCError("无法解压 go2rtc 发布包") from None
    raise Go2RTCError("go2rtc 发布包中缺少可执行文件")


def _install(target, system, arch, cancel, on_download):
    expected_size, expected_digest = ASSETS[system, arch]
    asset_stem = f"go2rtc_{system}_{arch}"
    directory = target.parent
    try:
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (directory / ".install.lock").open("a") as lock:
            _lock_install(lock, cancel)
            if not _compatible(target):
                _check_cancel(cancel)
                if on_download is not None:
                    on_download()
                with TemporaryFile(dir=directory) as archive:
                    _download(archive, f"{asset_stem}.tar.gz", expected_size, expected_digest, cancel)
                    with TemporaryDirectory(dir=directory, prefix=".install-") as staging:
                        candidate = Path(staging) / "go2rtc"
                        _extract(archive, asset_stem, candidate)
                        _check_cancel(cancel)
                        candidate.chmod(0o700)
                        if not _compatible(candidate):
                            raise Go2RTCError("下载的 go2rtc 无法在当前系统运行")
                        _check_cancel(cancel)
                        candidate.replace(target)
    except OSError as exc:
        detail = f"（{exc.strerror}）" if exc.strerror else ""
        raise Go2RTCError(f"安装 go2rtc 失败{detail}") from None


def resolve_go2rtc(cancel: Event | None = None, on_download: Callable[[], None] | None = None) -> str:
    """Find a compatible executable or install the pinned release into the user cache."""
    system = platform.system().lower()
    machine = platform.machine().lower()
    arch = ARCHITECTURES.get(machine, machine)
    search_path = which("go2rtc")
    target = _cache_root(system) / "bambu-status" / "go2rtc" / RELEASE / f"{system}-{arch}" / "go2rtc"
    candidates = (Path(search_path).absolute() if search_path else None, Path.home() / ".local/bin/go2rtc", target)
    for candidate in dict.fromkeys(candidates):
        _check_cancel(cancel)
        if candidate is not None and _compatible(candidate):
            _check_cancel(cancel)
            return str(candidate)

    if (system, arch) not in ASSETS:
        raise Go2RTCError(f"当前平台 {system}/{machine} 无法自动安装 go2rtc，请手动安装 1.10 或更高版本")
    _install(target, system, arch, cancel, on_download)
    _check_cancel(cancel)
    return str(target)
