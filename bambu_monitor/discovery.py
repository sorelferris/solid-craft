"""Discover Bambu printers from their local SSDP announcements."""

from dataclasses import dataclass
from ipaddress import IPv4Address, ip_network
import math
import re
import socket
import struct
import sys
from time import monotonic


DISCOVERY_PORT = 2021
MULTICAST = "239.255.255.250"
DEVICE_TYPE = "urn:bambulab-com:device:3dprinter:1"
LOCAL_NETWORKS = tuple(
    ip_network(network) for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16")
)


@dataclass(frozen=True)
class Device:
    host: str
    serial: str
    name: str
    model: str


def _header_text(headers, name):
    for suffix in ("bambu.com", "bambulab.com"):
        text = headers.get(f"{name}.{suffix}", "")
        if text:
            return "".join(character for character in text if character.isprintable())[:120].strip()
    return ""


def _device_from_packet(packet, sender):
    host = IPv4Address(sender[0])
    if not any(host in network for network in LOCAL_NETWORKS):
        return None
    try:
        first, *lines = packet.decode("utf-8").splitlines()
    except (UnicodeError, ValueError):
        return None
    if first.upper() not in ("NOTIFY * HTTP/1.1", "HTTP/1.1 200 OK"):
        return None
    headers = {}
    for line in lines:
        if not line:
            break
        key, separator, value = line.partition(":")
        if separator:
            headers.setdefault(key.strip().lower(), value.strip())
    if headers.get("nt", headers.get("st", "")).lower() != DEVICE_TYPE:
        return None
    if first.upper().startswith("NOTIFY") and headers.get("nts", "").lower() != "ssdp:alive":
        return None
    serial = headers.get("usn", "").upper()
    if not re.fullmatch(r"[A-Z0-9]{8,32}", serial):
        return None
    # The datagram source is the reachable LAN address. Location is untrusted text.
    return Device(str(host), serial, _header_text(headers, "devname") or serial, _header_text(headers, "devmodel"))


def _interface_addresses(listener):
    addresses = {"0.0.0.0"}
    if sys.platform.startswith("linux"):
        import fcntl

        # Linux SIOCGIFADDR gets IPv4 addresses without shell commands or Studio.
        for _, name in socket.if_nameindex():
            try:
                query = struct.pack("256s", name.encode()[:15])
                data = fcntl.ioctl(listener.fileno(), 0x8915, query)
                addresses.add(socket.inet_ntoa(data[20:24]))
            except OSError:
                continue
    else:
        try:
            addresses.update(info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET))
        except OSError:
            pass
    return addresses


def discover(timeout: float = 4) -> list[Device]:
    """Listen for local Bambu printer announcements for up to timeout seconds."""
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("发现超时必须为正数。")

    devices = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if sys.platform == "darwin":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        listener.bind(("", DISCOVERY_PORT))
        for address in _interface_addresses(listener):
            membership = socket.inet_aton(MULTICAST) + socket.inet_aton(address)
            try:
                listener.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
            except OSError:
                # Interface aliases may already be joined. Broadcast still works.
                continue
        deadline = monotonic() + timeout
        while (remaining := deadline - monotonic()) > 0:
            listener.settimeout(remaining)
            try:
                packet, sender = listener.recvfrom(4096)
            except socket.timeout:
                break
            device = _device_from_packet(packet, sender)
            if device is not None:
                devices[device.serial] = device
    return sorted(devices.values(), key=lambda device: (device.name.casefold(), device.host))
