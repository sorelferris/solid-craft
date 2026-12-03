"""Serve one paired printer's go2rtc stream to a browser."""

from base64 import b64decode
from contextlib import closing, suppress
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
import json
import os
from pathlib import Path
from queue import Empty, SimpleQueue
from secrets import token_urlsafe
from select import select
import socket
from subprocess import DEVNULL, Popen, TimeoutExpired
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, sleep
from urllib.parse import quote, urlsplit, urlunsplit

from .go2rtc import Go2RTCError, resolve_go2rtc


DEFAULT_PORT = 19841
SOURCE_UNREPORTED = "设备暂未上报"
SOURCE_DISABLED = "本地直播未开启"
SOURCE_INVALID = "设备上报的视频地址无效"
SOURCE_HINTS = {
    SOURCE_UNREPORTED: "等待打印机上报直播地址后，再按 v",
    SOURCE_DISABLED: "开启 LAN Only Liveview（打印机设置）",
    SOURCE_INVALID: "直播地址无效，请检查打印机的本地直播设置",
}
PLAYER = """<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>打印机直播</title>
<style>
body { margin: 0; background: #101216; color: #fff; font: 1rem system-ui, sans-serif; }
printer-video { display: block; height: 100dvh; }
p { position: absolute; top: 1rem; left: 1rem; margin: 0; padding: .5rem; background: #101216; }
</style>
<p role="status">正在连接打印机…</p>
<script type="module">
import {VideoRTC} from './video-rtc.js';
const status = document.querySelector('p');
class PrinterVideo extends VideoRTC {
    onopen() {
        super.onopen();
        this.onmessage.status = message => {
            if (message.type === 'error') status.textContent = '无法读取直播，请检查打印机的本地直播设置。';
        };
    }
    onclose() {
        status.hidden = false;
        status.textContent = '直播已断开，正在重连…';
        super.onclose();
    }
}
if ('MediaSource' in window || 'ManagedMediaSource' in window) {
    customElements.define('printer-video', PrinterVideo);
    const preview = document.createElement('printer-video');
    preview.mode = 'mse';
    preview.media = 'video';
    preview.src = new URL('video', location.href);
    document.body.prepend(preview);
    preview.video.muted = true;
    preview.video.addEventListener('playing', () => { status.hidden = true; });
} else {
    status.textContent = '浏览器缺少视频播放支持，请使用较新的浏览器。';
}
</script>
""".encode("utf-8")


class LiveviewError(Exception):
    """The browser player could not be started."""


def source_available(address):
    return address.startswith(("rtsps://", "rtsp://"))


def authority(host):
    return f"[{host}]" if ":" in host else host


def lan_address(host):
    for family, kind, protocol, _, peer in socket.getaddrinfo(host, 9, type=socket.SOCK_DGRAM):
        with socket.socket(family, kind, protocol) as route:
            try:
                route.connect(peer)
                source = route.getsockname()[0]
            except OSError:
                continue
            address = ip_address(source)
            if not (address.is_loopback or address.is_unspecified):
                return source
    raise LiveviewError("无法确定连接打印机的局域网地址。")


def paired_source(printer, address):
    url = urlsplit(address)
    host = printer.host.strip("[]")
    # Use the paired host, even if the report advertises a different host.
    host_port = authority(host)
    if url.port is not None:
        host_port += f":{url.port}"
    return urlunsplit((url.scheme, f"bblp:${{BAMBU_LIVEVIEW_CODE}}@{host_port}", url.path,
                       "", "backchannel=0#media=video"))


def unix_socket(path, timeout):
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        connection.settimeout(timeout)
        connection.connect(path)
    except OSError:
        connection.close()
        raise
    return connection


def wait_for_player(child, backend):
    deadline = monotonic() + 3
    while child.poll() is None and monotonic() < deadline:
        with closing(HTTPConnection("localhost", timeout=0.25)) as client:
            try:
                client.sock = unix_socket(backend, 0.25)
                client.request("GET", "/video-rtc.js")
                response = client.getresponse()
                if response.status == 200:
                    return response.read()
            except (OSError, HTTPException):
                pass
        sleep(0.05)
    raise LiveviewError("go2rtc 启动失败，请检查安装版本。")


class LiveviewRequest(BaseHTTPRequestHandler):
    rbufsize = 0
    timeout = 5

    def log_message(self, *_args):
        pass

    def do_GET(self):
        prefix = self.server.viewer_path
        if self.path == prefix:
            self.serve_asset(PLAYER, "text/html; charset=utf-8")
        elif self.path == prefix + "video-rtc.js":
            self.serve_asset(self.server.player_js, "text/javascript; charset=utf-8")
        elif self.path == prefix + "video":
            self.forward_video()
        else:
            self.send_error(404)

    def serve_asset(self, body, content_type):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        with suppress(OSError):
            self.wfile.write(body)

    def forward_video(self):
        key = self.headers.get("Sec-WebSocket-Key", "")
        try:
            valid_key = len(key) == 24 and len(b64decode(key, validate=True)) == 16
        except ValueError:
            valid_key = False
        if (not valid_key or self.headers.get("Upgrade", "").lower() != "websocket"
                or self.headers.get("Sec-WebSocket-Version") != "13"):
            self.send_error(400)
            return
        if self.headers.get("Origin") != "http://" + self.headers.get("Host", ""):
            self.send_error(403)
            return
        try:
            backend = unix_socket(self.server.backend, 5)
        except OSError:
            self.send_error(502)
            return
        # Only hand the backend the configured stream name and a validated handshake key.
        with backend, suppress(OSError):
            backend.sendall(("GET /api/ws?src=printer HTTP/1.1\r\nHost: localhost\r\n"
                             "Connection: Upgrade\r\nUpgrade: websocket\r\n"
                             f"Sec-WebSocket-Version: 13\r\nSec-WebSocket-Key: {key}\r\n\r\n").encode("ascii"))
            sockets = (self.connection, backend)
            while readable := select(sockets, (), (), 30)[0]:
                for source in readable:
                    data = source.recv(65536)
                    if not data:
                        return
                    target = backend if source is self.connection else self.connection
                    target.sendall(data)


class LiveviewServer(ThreadingHTTPServer):
    def __init__(self, host, port, backend, player_js, viewer_path):
        self.viewer_path = viewer_path
        self.player_js = player_js
        self.backend = backend
        if ":" in host:
            self.address_family = socket.AF_INET6
        super().__init__((host, port), LiveviewRequest)


class LiveviewPreparation:
    def __init__(self, printer, address):
        self.printer = printer
        self.address = address
        self.cancel = Event()
        self.downloading = Event()
        self.result = SimpleQueue()

    def resolve(self):
        try:
            executable = resolve_go2rtc(cancel=self.cancel, on_download=self.downloading.set)
        except Go2RTCError as exc:
            self.result.put(exc)
        except Exception as exc:
            self.result.put(Go2RTCError(f"准备 go2rtc 失败 · {type(exc).__name__}，按 v 重试"))
        else:
            self.result.put(executable)


class Liveview:
    def __init__(self, port=DEFAULT_PORT, lan=True):
        self.port = port
        self.lan = lan
        self.url = ""
        self.lan_url = ""
        self.message = ""
        self._blocked_address = None
        self._preparation = None
        self._listeners = []
        self._process = self._directory = None
        self._host = ""

    @property
    def preparing(self):
        return self._preparation is not None

    def start(self, printer, address):
        if self.url or self.preparing:
            return
        if not source_available(address):
            self._blocked_address = address
            self.message = SOURCE_HINTS.get(address, SOURCE_HINTS[SOURCE_INVALID])
            return
        self._blocked_address = None
        self.message = "正在准备网页直播…"
        self._preparation = LiveviewPreparation(printer, address)
        Thread(target=self._preparation.resolve, daemon=True).start()

    def _start_server(self, executable, printer, address):
        try:
            loopback = "127.0.0.1"
            lan_host = None
            lan_message = ""
            if self.lan:
                try:
                    lan_host = lan_address(printer.host.strip("[]"))
                except (OSError, LiveviewError):
                    lan_message = "未找到局域网地址，可使用本机 / SSH 链接"
            hosts = [loopback, lan_host] if lan_host else [loopback]
            self._directory = TemporaryDirectory(prefix="bambu-live-")
            directory = Path(self._directory.name)
            backend = str(directory / "video.sock")
            config = {
                "app": {"modules": ["api", "ws", "rtsp", "mp4"]},
                "api": {"listen": "", "unix_listen": backend, "allow_paths": ["/", "/api/ws"]},
                "rtsp": {"listen": ""},
                "webrtc": {"listen": ""},
                "streams": {"printer": paired_source(printer, address)},
            }
            path = directory / "go2rtc.json"
            path.touch(mode=0o600)
            path.write_text(json.dumps(config), encoding="utf-8")
            self._process = Popen([executable, "-c", str(path)], cwd=directory,
                                  env=dict(os.environ, BAMBU_LIVEVIEW_CODE=quote(printer.access_code, safe="")),
                                  stdin=DEVNULL, stdout=DEVNULL, stderr=DEVNULL)
            player_js = wait_for_player(self._process, backend)
            viewer_path = f"/{token_urlsafe(12)}/"
            port = self.port
            for host in hosts:
                try:
                    server = LiveviewServer(host, port, backend, player_js, viewer_path)
                except OSError as exc:
                    if host == loopback:
                        raise
                    reason = exc.strerror or type(exc).__name__
                    lan_message = f"局域网网页启动失败 · {reason}"
                    lan_host = None
                    continue
                port = server.server_port
                thread = Thread(target=server.serve_forever, args=(0.1,), daemon=True)
                self._listeners.append((server, thread))
            for _, thread in self._listeners:
                thread.start()
            self._host = printer.host
            self.url = f"http://{loopback}:{port}{viewer_path}"
            if lan_host:
                self.lan_url = f"http://{authority(lan_host)}:{port}{viewer_path}"
            self.message = lan_message
        except LiveviewError as exc:
            self.stop(str(exc))
        except OSError as exc:
            reason = exc.strerror or type(exc).__name__
            self.stop(f"无法启动网页直播 · {reason}")

    def update(self, printer, address):
        if self._blocked_address is not None and address != self._blocked_address:
            self._blocked_address = None
            self.message = ""
        preparation = self._preparation
        if preparation is not None:
            if (printer, address) != (preparation.printer, preparation.address):
                self.stop("打印机地址或直播状态已变化，按 v 重试")
                return
            if preparation.downloading.is_set():
                self.message = "正在下载并安装 go2rtc…"
            try:
                result = preparation.result.get_nowait()
            except Empty:
                return
            self._preparation = None
            if isinstance(result, Go2RTCError):
                self.message = str(result)
            else:
                self._start_server(result, printer, address)

        if self._process is None:
            return
        if self._process.poll() is not None:
            self.stop("网页直播已断开，按 v 重试")
        elif printer.host != self._host or not source_available(address):
            self.stop("打印机地址或直播状态已变化，按 v 重试")

    def stop(self, message=""):
        self._blocked_address = None
        if self._preparation is not None:
            self._preparation.cancel.set()
            self._preparation = None
        for server, thread in self._listeners:
            if thread.is_alive():
                server.shutdown()
                thread.join()
            server.server_close()
        self._listeners.clear()
        if self._process is not None:
            self._process.terminate()
            try:
                self._process.wait(timeout=1)
            except TimeoutExpired:
                self._process.kill()
                self._process.wait()
        if self._directory is not None:
            self._directory.cleanup()
        self._process = self._directory = None
        self.url = self.lan_url = ""
        self.message = message
