"""Read printer telemetry using the Bambu LAN MQTT service."""

from contextlib import contextmanager, suppress
from hashlib import sha256
from hmac import compare_digest
from ipaddress import IPv4Address, ip_network
import json
import math
from pathlib import Path
import re
import socket
import ssl
from tempfile import TemporaryDirectory
from time import monotonic, time_ns
from uuid import uuid4


MQTT_PORT = 8883
LAN_RANGES = tuple(ip_network(net) for net in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16",
))
MAX_PACKET = 4 * 1024 * 1024
SERIAL_PATTERN = re.compile(r"[A-Za-z0-9-]{4,64}")


class BambuError(Exception):
    """A printer could not be reached, authenticated, or queried."""


def _local_host(host):
    try:
        address = IPv4Address(host)
    except ValueError:
        raise BambuError("请输入有效的打印机局域网 IPv4 地址。") from None
    if not any(address in network for network in LAN_RANGES):
        raise BambuError("仅支持局域网私有地址和链路本地地址。")
    return str(address)


def _deadline(timeout):
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be a positive finite number")
    return monotonic() + timeout


def _remaining(deadline):
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError
    return remaining


@contextmanager
def _connection(host, deadline):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    # Pair with the printer's certificate directly. Status reads pin its hash
    # before sending the MQTT credentials.
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    with socket.create_connection((host, MQTT_PORT), timeout=_remaining(deadline)) as raw:
        raw.settimeout(_remaining(deadline))
        with context.wrap_socket(raw, server_hostname=host) as tls:
            certificate = tls.getpeercert(binary_form=True)
            if not certificate:
                raise BambuError("打印机未提供 TLS 证书。")
            yield tls, certificate


def probe(host: str, timeout: float = 4) -> tuple[str, str]:
    """Return a printer certificate's serial and SHA-256 fingerprint."""
    host = _local_host(host)
    try:
        with _connection(host, _deadline(timeout)) as (_, certificate):
            fingerprint = sha256(certificate).hexdigest()
    except TimeoutError:
        raise BambuError("连接打印机超时。") from None
    except OSError:
        raise BambuError("无法连接打印机的局域网 TLS 服务。") from None

    # The standard library's socket does not expose certificate fields on an
    # unverified connection. Use CPython's OpenSSL-backed PEM decoder.
    try:
        with TemporaryDirectory(prefix="bambu-status-") as directory:
            pem = Path(directory) / "printer.pem"
            pem.write_text(ssl.DER_cert_to_PEM_cert(certificate), encoding="ascii")
            decoded = ssl._ssl._test_decode_cert(str(pem))
    except (AttributeError, OSError, ValueError):
        raise BambuError("无法读取打印机证书中的序列号。") from None
    for names in decoded.get("subject", ()):
        for field, value in names:
            if field == "commonName" and SERIAL_PATTERN.fullmatch(value):
                return value, fingerprint
    raise BambuError("打印机证书未包含可识别的序列号。")


def _field(value):
    data = value.encode("utf-8")
    if len(data) > 65535 or b"\0" in data:
        raise BambuError("MQTT 登录字段格式无效。")
    return len(data).to_bytes(2, "big") + data


def _packet(header, body):
    size = len(body)
    prefix = bytearray([header])
    while size >= 128:
        size, digit = divmod(size, 128)
        prefix.append(digit | 128)
    prefix.append(size)
    return bytes(prefix) + body


def _read(sock, size, deadline):
    data = bytearray()
    while len(data) < size:
        sock.settimeout(_remaining(deadline))
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise ConnectionError
        data.extend(chunk)
    return bytes(data)


def _recv(sock, deadline):
    header = _read(sock, 1, deadline)[0]
    size = 0
    for shift in range(0, 28, 7):
        digit = _read(sock, 1, deadline)[0]
        size += (digit & 127) << shift
        if size > MAX_PACKET:
            raise BambuError("打印机状态报文超出大小限制。")
        if not digit & 128:
            return header, _read(sock, size, deadline)
    raise BambuError("打印机返回了无效的 MQTT 报文。")


def _send(sock, header, body, deadline):
    sock.settimeout(_remaining(deadline))
    sock.sendall(_packet(header, body))


def _login(sock, access_code, report_topic, deadline):
    client = "bambu-status-" + uuid4().hex[:10]
    connect = _field("MQTT") + b"\x04\xc2\x00\x1e"
    connect += _field(client) + _field("bblp") + _field(access_code)
    _send(sock, 0x10, connect, deadline)
    header, reply = _recv(sock, deadline)
    if header != 0x20 or len(reply) != 2:
        raise BambuError("打印机返回了无效的 MQTT 登录响应。")
    if reply[1] in (4, 5):
        raise BambuError("打印机拒绝了访问码。")
    if reply[1] != 0:
        raise BambuError(f"打印机拒绝 MQTT 连接（代码 {reply[1]}）。")

    _send(sock, 0x82, b"\x00\x01" + _field(report_topic) + b"\x00", deadline)
    while True:
        header, reply = _recv(sock, deadline)
        # The broker can send a retained status before SUBACK. The request
        # below asks for fresh status instead of using that queued snapshot.
        if header >> 4 == 3:
            continue
        if header != 0x90 or reply != b"\x00\x01\x00":
            raise BambuError("打印机拒绝了状态订阅。")
        return


def _parse_report(header, message, topic):
    if header >> 4 != 3 or header & 1 or len(message) < 2:
        return None
    topic_end = 2 + int.from_bytes(message[:2], "big")
    if message[2:topic_end] != topic:
        return None
    # The client subscribes at QoS 0, so it expects no packet ID.
    if header & 0x06:
        return None
    try:
        body = json.loads(message[topic_end:])
    except (UnicodeError, ValueError, RecursionError):
        return None
    report = body.get("print") if isinstance(body, dict) else None
    return report if isinstance(report, dict) else None


def _merge(target, report):
    for key, value in report.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _merge(target[key], value)
        else:
            target[key] = value


def _has_status(report):
    return any(report.get(key) is not None for key in ("gcode_state", "mc_percent", "nozzle_temper"))


def _annotate_hms(report):
    alarms = report.get("hms")
    if isinstance(alarms, list):
        for alarm in alarms:
            if not isinstance(alarm, dict):
                continue
            try:
                attr, code = int(alarm["attr"]), int(alarm["code"])
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            registers = (attr >> 16, attr, code >> 16, code)
            alarm["hms_code"] = "-".join(f"{word & 0xFFFF:04X}" for word in registers)
    return report


def read_status(host: str, serial: str, access_code: str, fingerprint: str, timeout: float = 5) -> dict:
    """Request a fresh, read-only snapshot from a previously paired printer."""
    host = _local_host(host)
    if not SERIAL_PATTERN.fullmatch(serial):
        raise BambuError("打印机序列号格式无效。")
    if not access_code:
        raise BambuError("请输入打印机的局域网访问码。")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", fingerprint):
        raise BambuError("配对记录缺少有效的 TLS 证书指纹。")
    report_topic = f"device/{serial}/report"
    topic_bytes = report_topic.encode("ascii")
    request = {"pushing": {
        "sequence_id": str(time_ns() // 1_000_000), "command": "pushall",
        "version": 1, "push_target": 1,
    }}
    body = _field(f"device/{serial}/request") + json.dumps(request).encode("ascii")
    snapshot = {}
    deadline = _deadline(timeout)
    try:
        with _connection(host, deadline) as (sock, certificate):
            if not compare_digest(sha256(certificate).hexdigest(), fingerprint.lower()):
                raise BambuError("打印机证书指纹已变化，请重新配对。")
            _login(sock, access_code, report_topic, deadline)
            _send(sock, 0x30, body, deadline)
            try:
                while True:
                    header, message = _recv(sock, deadline)
                    report = _parse_report(header, message, topic_bytes)
                    if report is not None:
                        full = report.get("command") == "push_status" and report.get("msg") in (0, "0")
                        if full and _has_status(report):
                            return _annotate_hms(report)
                        _merge(snapshot, report)
            except (TimeoutError, ConnectionError):
                if _has_status(snapshot):
                    return _annotate_hms(snapshot)
                raise BambuError("打印机未返回实时状态，请检查局域网连接。") from None
            finally:
                with suppress(OSError):
                    _send(sock, 0xE0, b"", deadline)
    except TimeoutError:
        raise BambuError("连接打印机超时。") from None
    except OSError:
        raise BambuError("无法读取打印机的局域网状态。") from None
