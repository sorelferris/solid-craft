"""Pair printers, manage local devices, and run the status dashboard."""

import argparse
import curses
from dataclasses import replace
from datetime import datetime
from getpass import getpass
import math
from queue import SimpleQueue
import signal
import sys
from threading import Event, Thread
from time import monotonic

from .discovery import discover
from .liveview import DEFAULT_PORT, Liveview
from .profiles import Printer, ProfileError, Profiles
from .transport import BambuError, probe, read_status
from .ui import Monitor, dashboard


def display(value):
    return "".join(char for char in str(value) if char.isprintable())


def describe(printer):
    return "  ".join(display(value) for value in (printer.name, printer.model, printer.host, printer.serial) if value)


def safe_error(exc, access_code):
    message = str(exc)
    return display(message.replace(access_code, "[访问码]") if access_code else message)


def scan():
    print("正在发现局域网内的打印机…", flush=True)
    try:
        return discover(timeout=5)
    except OSError as exc:
        print(f"自动发现失败 · {display(exc)}")
        return []


def select_discovered():
    devices = scan()
    if not devices:
        print("没有收到打印机的发现消息。")
        return None, input("打印机 IP（回车返回）> ").strip()
    for index, device in enumerate(devices, 1):
        print(f"  {index:>2}. {describe(device)}")
    while True:
        default = " [1]" if len(devices) == 1 else ""
        choice = input(f"选择设备{default}，m 手动输入 IP，q 返回 > ").strip().lower()
        if choice == "q":
            return None, ""
        if choice == "m":
            return None, input("打印机 IP（回车返回）> ").strip()
        if not choice and len(devices) == 1:
            choice = "1"
        if choice.isascii() and choice.isdigit() and 1 <= int(choice) <= len(devices):
            device = devices[int(choice) - 1]
            return device, device.host
        print("请输入列表中的设备编号。")


def query(printer, timeout=5):
    return read_status(printer.host, printer.serial, printer.access_code, printer.fingerprint, timeout=timeout)


def pair(profiles, manual_host=None):
    device, host = (None, manual_host) if manual_host else select_discovered()
    if not host:
        return None
    serial, fingerprint = probe(host, timeout=5)
    if device and device.serial and device.serial.casefold() != serial.casefold():
        raise BambuError("发现消息与打印机证书的序列号不一致。请核对打印机上的 IP。")
    known = profiles.printers.get(serial)
    model = device.model if device and device.model else known.model if known else ""
    if model == "N6" or (not model and serial.startswith("20P")):
        model = "X2D"
    name = (device.name if device and device.name else known.name if known else "") or model or "Bambu Lab"
    print(f"配对  {display(name)}  {display(host)}  {display(serial)}")
    print("请在打印机设置中查看局域网访问码。")
    while True:
        access_code = getpass("局域网访问码（回车返回）> ").strip()
        if not access_code:
            return None
        printer = Printer(host, serial, name, model, access_code, fingerprint)
        try:
            print("正在验证访问码…", flush=True)
            query(printer, timeout=8)
        except (OSError, BambuError) as exc:
            print(f"配对失败 · {safe_error(exc, access_code)}")
            continue
        profiles.remember(printer)
        print(f"已配对  {display(printer.name)}  {display(printer.host)}")
        return printer


def paired_printer(profiles, selector):
    needle = selector.casefold()
    matches = [printer for printer in profiles.printers.values()
               if needle in (printer.serial.casefold(), printer.host.casefold(), printer.name.casefold())]
    if len(matches) != 1:
        raise ValueError("无法唯一匹配已配对的设备。可用 bambu-status devices 查看 IP 和序列号。")
    return matches[0]


def choose_paired(profiles):
    printers = list(profiles.printers.values())
    if not printers:
        return pair(profiles)
    for index, printer in enumerate(printers, 1):
        active = "*" if printer.serial == profiles.selected else " "
        print(f" {active}{index:>2}. {describe(printer)}")
    while True:
        choice = input("选择设备，p 配对新设备，q 或回车返回 > ").strip().lower()
        if not choice or choice == "q":
            return None
        if choice == "p":
            return pair(profiles)
        if choice.isascii() and choice.isdigit() and 1 <= int(choice) <= len(printers):
            printer = printers[int(choice) - 1]
            profiles.select(printer.serial)
            return printer
        print("请输入列表中的设备编号。")


def poll_printer(printer, interval, updates, stop):
    failures = 0
    next_discovery = 0.0
    while not stop.is_set():
        started = monotonic()
        sample = None
        error = ""
        try:
            sample = query(printer)
        except (OSError, BambuError) as exc:
            error = safe_error(exc, printer.access_code)
            failures += 1
        if sample is None and failures >= 2 and monotonic() >= next_discovery and not stop.is_set():
            next_discovery = monotonic() + 30
            try:
                devices = discover(timeout=3)
                match = next((device for device in devices
                              if device.serial.casefold() == printer.serial.casefold() and device.host != printer.host), None)
                if match and not stop.is_set():
                    moved = replace(printer, host=match.host)
                    sample = query(moved)
                    printer, error = moved, ""
            except (OSError, BambuError):
                pass
        received = monotonic()
        if sample is not None:
            failures = 0
        updates.put((printer, sample, error, datetime.now(), received, received - started))
        stop.wait(max(0, interval - (received - started)))


def exit_dashboard(signum, _frame):
    raise SystemExit(128 + signum)


def run_dashboard(profiles, printer, interval, liveview):
    stop = Event()
    updates = SimpleQueue()
    monitor = Monitor(x2d=printer.model.upper() in ("X2D", "N6") or printer.serial.startswith("20P"))
    worker = Thread(target=poll_printer, args=(printer, interval, updates, stop), daemon=True)
    handlers = {sig: signal.signal(sig, exit_dashboard) for sig in (signal.SIGHUP, signal.SIGTERM)}
    try:
        worker.start()
        while True:
            devices = tuple(profiles.printers.values())
            action, current, chosen = curses.wrapper(dashboard, printer, interval, updates, monitor, liveview, devices)
            if current.host != printer.host:
                profiles.update_host(printer.serial, current.host)
                printer = current
            if action == "quit":
                return action, current
            try:
                if action == "pair":
                    chosen = pair(profiles)
                else:
                    profiles.select(chosen.serial)
            except (OSError, ValueError, BambuError, ProfileError) as exc:
                print(f"无法切换设备 · {display(exc)}")
                input("按回车返回监控 > ")
                continue
            # A changed display name or model alone does not need a new connection.
            if chosen is not None and replace(chosen, name=current.name, model=current.model) != current:
                return "switch", chosen
    finally:
        stop.set()
        try:
            liveview.stop()
        finally:
            for sig, handler in handlers.items():
                signal.signal(sig, handler)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="bambu-status", description="独立查看拓竹打印机的局域网状态。")
    parser.add_argument("--host", help="使用 IP 选择设备或手动配对。")
    parser.add_argument("--printer", help="选择已配对设备的名称、IP 或序列号。")
    parser.add_argument("--interval", type=float, default=5, help="状态查询间隔，单位秒（默认 5）。")
    parser.add_argument("--liveview-lan", action=argparse.BooleanOptionalAction, default=True,
                        help="通过局域网开放网页直播（默认开启）。")
    parser.add_argument("--liveview-port", type=int, default=DEFAULT_PORT,
                        help=f"网页直播端口（默认 {DEFAULT_PORT}）。")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("discover", help="列出局域网内发现的打印机。")
    pair_parser = commands.add_parser("pair", help="发现并配对打印机。")
    pair_parser.add_argument("--host", dest="pair_host", help="直接配对指定 IP 的打印机。")
    commands.add_parser("devices", help="列出工具中已配对的设备。")
    forget_parser = commands.add_parser("forget", help="移除工具中的本地配对记录。")
    forget_parser.add_argument("device", help="已配对设备的名称、IP 或序列号。")
    args = parser.parse_args(argv)
    if not math.isfinite(args.interval) or args.interval <= 0:
        parser.error("--interval 必须是大于零的有限数值。")
    if args.host and args.printer:
        parser.error("--host 和 --printer 只能选择一个。")
    if not 1 <= args.liveview_port <= 65535:
        parser.error("--liveview-port 必须在 1 到 65535 之间。")
    try:
        if args.command == "discover":
            devices = scan()
            if not devices:
                print("没有发现设备。可以用 bambu-status pair --host IP 手动配对。")
                return 1
            for device in devices:
                print(describe(device))
            return 0
        profiles = Profiles()
        if args.command == "devices":
            for printer in profiles.printers.values():
                print(f"{'*' if printer.serial == profiles.selected else ' '} {describe(printer)}")
            if not profiles.printers:
                print("还没有配对设备。运行 bambu-status pair 开始配对。")
            return 0
        if args.command == "forget":
            printer = paired_printer(profiles, args.device)
            profiles.forget(printer.serial)
            print(f"已移除本地配对  {display(printer.name)}")
            return 0
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            parser.error("监控和配对需要交互式终端。")
        if args.command == "pair":
            return 0 if pair(profiles, args.pair_host or args.host) else 1
        if args.host:
            printer = next((device for device in profiles.printers.values() if device.host == args.host), None)
            if printer:
                profiles.select(printer.serial)
            else:
                printer = pair(profiles, args.host)
        elif args.printer:
            printer = paired_printer(profiles, args.printer)
            profiles.select(printer.serial)
        else:
            printer = profiles.printers.get(profiles.selected) or choose_paired(profiles)
        liveview = Liveview(args.liveview_port, args.liveview_lan)
        while printer is not None:
            action, printer = run_dashboard(profiles, printer, args.interval, liveview)
            if action == "quit":
                break
        return 0
    except (OSError, ValueError, BambuError, ProfileError) as exc:
        print(f"bambu-status · {display(exc)}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
