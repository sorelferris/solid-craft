"""Terminal views for live printer reports."""

import curses
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import math
from pathlib import Path
from queue import Empty
import re
from time import monotonic
import unicodedata
from urllib.parse import urlsplit, urlunsplit

from .liveview import SOURCE_DISABLED, SOURCE_INVALID, SOURCE_UNREPORTED, source_available

TEMPERATURES = (
    ("喷嘴", "nozzle_temper", "nozzle_target_temper"),
    ("热床", "bed_temper", "bed_target_temper"),
    ("腔体", "chamber_temper", "chamber_target_temper"),
)
STATE_NAMES = {
    "RUNNING": "打印中",
    "PREPARE": "准备中",
    "PAUSE": "已暂停",
    "FINISH": "已完成",
    "FAILED": "打印失败",
    "IDLE": "空闲",
}
SPEED_MODES = {1: "静音", 2: "标准", 3: "运动", 4: "狂暴"}
TREND_SECONDS = 600
JOB_TREND_SECONDS = 1800
ACTIVE_JOB_STATES = {"PREPARE", "RUNNING", "PAUSE"}
PRINT_STAGES = {
    0: "打印中", 1: "自动调平", 2: "热床预热", 3: "振动补偿", 4: "换料",
    5: "G-code 暂停", 6: "缺料暂停", 7: "喷嘴加热", 8: "流量校准",
    9: "扫描热床", 10: "检查首层", 11: "识别打印板", 13: "回零", 14: "清洁喷嘴",
    16: "用户暂停", 20: "喷嘴温度异常暂停", 21: "热床温度异常暂停",
    22: "退料", 24: "进料", 26: "AMS 离线暂停", 29: "腔体冷却",
    49: "腔体加热", 54: "等待热床升温", 69: "喷嘴冷却",
}


def mapping(value):
    return value if isinstance(value, dict) else {}


def records(value):
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def merge_report(previous, delta):
    result = previous.copy()
    for key, value in delta.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_report(result[key], value)
        else:
            result[key] = value
    return result


def number(value):
    try:
        parsed = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) and parsed >= 0 else None


def integer(value):
    parsed = number(value)
    return str(int(parsed)) if parsed is not None else "—"


def duration(minutes):
    parsed = number(minutes)
    if parsed is None:
        return "—"
    hours, minutes = divmod(int(parsed), 60)
    return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"


def temperatures(report):
    measured = {sensor: number(report.get(sensor)) for _, sensor, _ in TEMPERATURES}
    if measured["chamber_temper"] is None:
        chamber = mapping(mapping(report.get("device")).get("ctc"))
        measured["chamber_temper"] = number(mapping(chamber.get("info")).get("temp"))
    return measured


def sparkline(samples, length, now, window=TREND_SECONDS, min_span=4):
    if length < 1:
        return ""
    start = now - window
    values = [None] * length
    for time, value in samples:
        if time >= start:
            cell = min(length - 1, int((time - start) * length / window))
            values[cell] = value
    present = [v for v in values if v is not None]
    if not present:
        return ""
    base = min(present)
    scale = max(max(present) - base, min_span)
    bars = "▁▂▃▄▅▆▇█"
    return "".join("·" if v is None else bars[round(7 * (v - base) / scale)] for v in values)


def cell_width(char):
    if not char.isprintable() or unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in "WF" else 1


def text_width(value):
    return sum(map(cell_width, value))


def write(screen, y, x, value, style=0, limit=None):
    height, width = screen.getmaxyx()
    if not (0 <= y < height and 0 <= x < width - 1):
        return
    remaining = width - x - 1
    if limit is not None:
        remaining = min(remaining, limit)
    text = []
    for char in str(value):
        if not char.isprintable():
            continue
        cells = cell_width(char)
        if cells > remaining:
            break
        text.append(char)
        remaining -= cells
    if text:
        try:
            screen.addstr(y, x, "".join(text), style)
        except curses.error:
            pass  # A terminal resize can invalidate the preceding bounds.


def frame(screen, y, x, width, height, title, style):
    write(screen, y, x, "╭" + "─" * (width - 2) + "╮", style)
    write(screen, y, x + 2, f" {title} ", style | curses.A_BOLD, width - 4)
    for row in range(y + 1, y + height - 1):
        write(screen, row, x, "│", style)
        write(screen, row, x + width - 1, "│", style)
    write(screen, y + height - 1, x, "╰" + "─" * (width - 2) + "╯", style)


def state_label(report):
    state = str(report.get("gcode_state") or "—")
    return STATE_NAMES.get(state, state)


def task_name(report):
    if report.get("gcode_state") == "IDLE":
        return "—"
    return report.get("subtask_name") or Path(str(report.get("gcode_file") or "—")).name


def liveview_address(report):
    value = mapping(report.get("ipcam")).get("rtsp_url")
    if not isinstance(value, str) or not value.strip():
        return SOURCE_UNREPORTED
    value = value.strip()
    if value.casefold() in ("disable", "disabled", "off"):
        return SOURCE_DISABLED
    try:
        url = urlsplit(value)
        host, port = url.hostname, url.port
        if url.scheme in ("rtsp", "rtsps") and host and not any(c.isspace() for c in host):
            authority = f"[{host}]" if ":" in host else host
            if port is not None:
                authority += f":{port}"
            # Omit authentication in userinfo, query parameters, and fragments.
            return urlunsplit((url.scheme, authority, url.path, "", ""))
    except ValueError:
        pass
    return SOURCE_INVALID


def camera_rows(report, liveview, width, palette):
    border, good, _, warning = palette
    rows = []
    addresses = []
    if liveview.lan_url:
        addresses.append(("局域网网页", "LAN", liveview.lan_url, good))
    if liveview.url:
        addresses.append(("本机 / SSH", "SSH", liveview.url, good))
    addresses.append(("打印机直连", "RTSP", liveview_address(report), border))
    unlabeled = False
    for label, short, address, color in addresses:
        long_row = f"{label}  {address}"
        short_row = f"{short} {address}"
        if text_width(long_row) <= width:
            rows.append((long_row, color))
        elif text_width(short_row) <= width:
            rows.append((short_row, color))
        elif source_available(address) or address.startswith("http://"):
            # Keep the URL on one line when only its label would overflow.
            unlabeled = True
            line = ""
            used = 0
            for char in filter(str.isprintable, address):
                cells = cell_width(char)
                if line and used + cells > width:
                    rows.append((line, color))
                    line = ""
                    used = 0
                line += char
                used += cells
            rows.append((line, color))
        else:
            rows.append((address, color))
    if liveview.message:
        rows.append((liveview.message, border if liveview.preparing else warning))
    title = "直播地址"
    if unlabeled:
        title += " · " + "/".join(short for _, short, _, _ in addresses)
    return title, rows


def print_phase(report):
    if report.get("gcode_state") not in ACTIVE_JOB_STATES:
        return state_label(report)
    stage = number(report.get("stg_cur"))
    if stage == 0 and report.get("gcode_state") != "RUNNING":
        return state_label(report)
    return PRINT_STAGES.get(stage, state_label(report))


def print_eta(report, observed):
    remaining = number(report.get("mc_remaining_time"))
    if report.get("gcode_state") == "RUNNING" and observed and remaining is not None and remaining < 525600:
        return observed + timedelta(minutes=remaining)
    return None


def current_alarms(report):
    return {item["hms_code"]: item for item in records(report.get("hms")) if item.get("hms_code")}


def alarm_rows(report):
    rows = []
    for code, item in current_alarms(report).items():
        timestamp = str(item.get("ts_unix") or "")
        if len(timestamp) == 14 and timestamp.isdigit():
            timestamp = f"  {timestamp[4:6]}-{timestamp[6:8]} {timestamp[8:10]}:{timestamp[10:12]}"
        else:
            timestamp = ""
        title = str(item.get("title") or item.get("message") or "HMS 上报")
        rows.append((f"{title}  {code}{timestamp}", title != "HMS 上报"))
    error = str(report.get("print_error") or "0")
    try:
        error_code = int(error, 16 if error.startswith("0x") else 10)
    except ValueError:
        error_code = None
    if error_code:
        code = f"{error_code & 0xFFFFFFFF:08X}"
        rows.insert(0, (f"打印错误  {code}", True))
    elif error_code is None:
        rows.insert(0, (f"打印错误  {error}", True))
    return rows


def job_alert_rows(monitor, stale, warning):
    rows = []
    if monitor.error:
        rows.append((monitor.error, warning | curses.A_BOLD))
    prefix = "上次告警" if stale else "告警"
    alarms = alarm_rows(monitor.report)
    if alarms:
        notice = next((message for message, attention in alarms if attention), alarms[0][0])
        others = f" · 另 {len(alarms) - 1} 项" if len(alarms) > 1 else ""
        rows.append((f"{prefix}  {notice}{others}", warning | curses.A_BOLD))
    elif monitor.report.get("gcode_state") in ("PAUSE", "FAILED"):
        reason = str(monitor.report.get("fail_reason") or "").strip()
        if reason not in ("", "0"):
            rows.append((f"{prefix}  {reason}", warning | curses.A_BOLD))
    return rows


@dataclass
class Monitor:
    x2d: bool = False
    report: dict = field(default_factory=dict)
    history: dict = field(default_factory=lambda: {key: deque(maxlen=2048) for _, key, _ in TEMPERATURES})
    progress: deque = field(default_factory=lambda: deque(maxlen=2048))
    eta: deque = field(default_factory=lambda: deque(maxlen=2048))
    events: deque = field(default_factory=lambda: deque(maxlen=30))
    updated: datetime | None = None
    seen: float | None = None
    phase_since: float | None = None
    query_time: float | None = None
    error: str = ""

    def sample(self, report, error, timestamp, received, query_time):
        label = timestamp.strftime("%H:%M:%S")
        if report is None:
            if error and not self.error:
                self.events.appendleft((f"{label}  状态读取中断", True))
            self.error = error
            return

        previous = self.report
        if report.get("command") != "push_status" or report.get("msg") not in (0, "0"):
            report = merge_report(previous, report)
        if self.error:
            self.events.appendleft((f"{label}  状态读取恢复", False))
        old_name, name = task_name(previous), task_name(report)
        old_phase, phase = print_phase(previous), print_phase(report)
        state = report.get("gcode_state")
        old_state = previous.get("gcode_state")
        new_job = (name != old_name or report.get("plate_idx") != previous.get("plate_idx")
                   or (state in ACTIVE_JOB_STATES and old_state not in ACTIVE_JOB_STATES))
        if new_job:
            self.progress.clear()
            self.eta.clear()
        if self.phase_since is None or self.error or new_job or old_phase != phase:
            self.phase_since = received
        if state_label(previous) != state_label(report) or old_name != name:
            event = state_label(report)
            if name != "—":
                event += f"  {name}"
            self.events.appendleft((f"{label}  {event}", state in ("FAILED", "PAUSE")))
        if phase != old_phase and phase != state_label(report):
            self.events.appendleft((f"{label}  进入阶段  {phase}", state == "PAUSE"))
        old_percent = number(previous.get("mc_percent"))
        percent = number(report.get("mc_percent"))
        if (old_name == name and report.get("gcode_state") == "RUNNING"
                and old_percent is not None and percent is not None and old_percent // 10 < percent // 10):
            layer = integer(report.get("layer_num"))
            self.events.appendleft((f"{label}  进度 {percent:g}%  ·  第 {layer} 层", False))
        if self.seen is not None and "hms" in previous and "hms" in report:
            old_alarms, alarms = current_alarms(previous), current_alarms(report)
            for code in alarms.keys() - old_alarms.keys():
                item = alarms[code]
                title = str(item.get("title") or item.get("message") or "HMS 上报")
                self.events.appendleft((f"{label}  {title}  {code}", title != "HMS 上报"))
            for code in old_alarms.keys() - alarms.keys():
                self.events.appendleft((f"{label}  HMS 解除  {code}", False))
        self.report, self.updated, self.seen, self.query_time, self.error = report, timestamp, received, query_time, ""
        if state in ACTIVE_JOB_STATES:
            eta = print_eta(report, timestamp)
            self.progress.append((received, percent))
            self.eta.append((received, eta.timestamp() / 60 if eta else None))
        for samples in (self.progress, self.eta):
            while samples and samples[0][0] < received - JOB_TREND_SECONDS:
                samples.popleft()
        for key, value in temperatures(report).items():
            samples = self.history[key]
            samples.append((received, value))
            while samples and samples[0][0] < received - TREND_SECONDS:
                samples.popleft()


def scaled_percent(value):
    current = number(value)
    return f"{current:g}%" if current is not None else "—"


def join_fields(fields, width):
    lines = []
    line = ""
    for field in filter(None, fields):
        if line and text_width(line + "  ·  " + field) > width:
            lines.append(line)
            line = ""
        line = f"{line}  ·  {field}" if line else field
    if line:
        lines.append(line)
    return lines


def job_header_rows(report, width, palette, show_bar=True, stale=False):
    _, good, _, warning = palette
    state = report.get("gcode_state")
    style = curses.A_DIM if stale else (warning if state in ("FAILED", "PAUSE") else good) | curses.A_BOLD
    name = str(task_name(report))
    history = "上次 " if stale else ""
    header = state_label(report)
    if name != "—":
        header += f"  ·  {name}"
    progress = number(report.get("mc_percent")) if state not in (None, "IDLE") else None
    if progress is None:
        return [(history + header, style)]

    progress = min(100, progress)
    percent = f"{progress:g}%"
    prefix = f"{'上次进度' if stale else '进度'}  {percent}  "
    bar_width = width - text_width(prefix)
    if not show_bar or bar_width < 8:
        return [(f"{history}{percent}  {header}", style)]

    filled = round(progress * bar_width / 100)
    if 0 < progress < 100:
        filled = min(bar_width - 1, max(1, filled))
    bar = "█" * filled + "░" * (bar_width - filled)
    return [(history + header, style), (prefix + bar, style)]


def job_detail_rows(monitor, now, width, palette, charts, stale=False):
    _, good, _, warning = palette
    report = monitor.report
    state = report.get("gcode_state")
    if state in (None, "IDLE"):
        return []
    color = warning if state in ("FAILED", "PAUSE") else good
    eta = print_eta(report, monitor.updated) if not stale else None
    layer, total = (integer(report.get(key)) for key in ("layer_num", "total_layer_num"))
    timing = [
        f"层 {layer}/{total}" if (layer, total) != ("—", "—") else "",
        f"{'上次剩余' if stale else '剩余'} {duration(report['mc_remaining_time'])}"
        if number(report.get("mc_remaining_time")) is not None else "",
        f"预计 {eta:%H:%M} 完成" if eta else "",
    ]
    rows = [(line, 0) for line in join_fields(timing, width)]

    if state in ACTIVE_JOB_STATES:
        phase = f"阶段 {print_phase(report)}"
        if monitor.phase_since is not None and monitor.seen is not None:
            minutes, seconds = divmod(max(0, int(monitor.seen - monitor.phase_since)), 60)
            phase += f" {minutes}m {seconds:02d}s"
        rows.append((phase, color))

    source = str(report.get("print_type") or "")
    source = {"local": "本地", "cloud": "云端"}.get(source, source)
    plate = number(report.get("plate_idx"))
    speed = SPEED_MODES.get(number(report.get("spd_lvl")), "")
    multiplier = scaled_percent(report.get("spd_mag"))
    details = [
        f"当前盘 {int(plate)}" if plate is not None and plate >= 1 else "",
        f"来源 {source}" if source else "",
        "速度 " + " ".join(filter(None, (speed, multiplier if multiplier != "—" else "")))
        if speed or multiplier != "—" else "",
    ]
    if state == "PREPARE":
        prepared = scaled_percent(report.get("gcode_file_prepare_percent", report.get("prepare_per")))
        if prepared != "—":
            details.append(f"文件准备 {prepared}")
    file = report.get("gcode_file")
    if isinstance(file, str) and file and Path(file).name != str(task_name(report)):
        details.append(f"文件 {Path(file).name}")
    rows.extend((line, curses.A_DIM) for line in join_fields(details, width))
    if charts:
        rows.extend(trend_rows(monitor, now, width, palette))
    return rows


def fan_rows(report):
    fans = (
        ("部件", "cooling_fan_speed"), ("辅助", "big_fan1_speed"),
        ("腔体", "big_fan2_speed"), ("热端", "heatbreak_fan_speed"),
    )
    return [f"{label} {integer(report[key])}" for label, key in fans if number(report.get(key)) is not None]


def chamber_light(report):
    for light in records(report.get("lights_report")):
        if light.get("node") == "chamber_light":
            return {"on": "开启", "off": "关闭", "flashing": "闪烁"}.get(light.get("mode"), "—")
    return None


def thermal_rows(monitor, now, width, color):
    report = monitor.report
    measured = temperatures(report)
    rows = []
    for label, sensor, target_sensor in TEMPERATURES:
        current, target = measured[sensor], number(report.get(target_sensor))
        reading = f"{current:g} °C" if current is not None else "—"
        if target is not None:
            reading += f" → {target:g} °C"
        line = f"{label}  {reading}"
        gap = max(2, 25 - text_width(line))
        graph = sparkline(monitor.history[sensor], width - text_width(line) - gap, now)
        if graph:
            line += " " * gap + graph
        rows.append((line, color))

    fans = fan_rows(report)
    if fans:
        fans[0] = f"风扇档位  {fans[0]}"
    light = chamber_light(report)
    if light:
        fans.append(f"腔灯 {light}")
    rows.extend((line, 0) for line in join_fields(fans, width))
    return rows


def filament_description(tray, remaining=False):
    material = str(tray.get("tray_type") or "—")
    color = str(tray.get("tray_color") or "")
    parts = [material]
    if re.fullmatch(r"[\dA-Fa-f]{8}", color):
        parts.append(f"#{color[:6].upper()}")
    estimate = number(tray.get("remain"))
    if remaining and str(tray.get("tag_uid") or "").strip("0") and estimate is not None and estimate <= 100:
        parts.append(f"约 {estimate:g}%")
    return "  ".join(parts)


def x2d_active_tool(report):
    extruder = mapping(mapping(report.get("device")).get("extruder"))
    state = number(extruder.get("state"))
    if state is None or int(state) & 0x0F != 2:
        return "", {}, ""
    tool_id = (int(state) >> 4) & 0x0F
    label = {0: "副喷嘴", 1: "主喷嘴"}.get(tool_id, "")
    selected = next((item for item in records(extruder.get("info")) if number(item.get("id")) == tool_id), {})
    spool_code = number(selected.get("snow"))
    if not label or spool_code is None:
        return label, selected, ""
    unit_id, slot_id = (int(spool_code) >> 8) & 0xFF, int(spool_code) & 0xFF
    if unit_id in (254, 255):
        external = records(report.get("vir_slot"))
        for index, tray in enumerate(external, 1):
            if number(tray.get("id")) == unit_id:
                return label, selected, f"外置 {index}  {filament_description(tray)}"
        return label, selected, "外置料架"
    ams = mapping(report.get("ams"))
    for index, unit in enumerate(records(ams.get("ams")), 1):
        if number(unit.get("id")) == unit_id:
            tray = next((item for item in records(unit.get("tray")) if number(item.get("id")) == slot_id), {})
            return label, selected, f"AMS {index} · 槽 {slot_id + 1}  {filament_description(tray)}"
    return label, selected, ""


def ams_slot_summary(slots, width):
    tokens = []
    numbers = []
    current_slot = ""
    current_material = ""
    for slot_id, tray, active in slots:
        material = str(tray.get("tray_type") or "—")
        slot = f"{'›' if active else ''}{slot_id + 1}"
        typed = f"{slot}:{material}"
        tokens.append(typed)
        numbers.append(f"{slot}·" if material == "—" else slot)
        if active:
            current_slot = slot
            current_material = material

    numbered = " ".join(numbers)
    selected_material = f"{numbered} · {current_material}" if current_material else numbered
    for summary in (" ".join(tokens), selected_material, numbered):
        if text_width(summary) <= width:
            return summary
    return current_slot or numbered


def supply_rows(report, x2d=False, width=80):
    ams = mapping(report.get("ams"))
    units = records(ams.get("ams"))
    external = records(report.get("vir_slot"))
    device = mapping(report.get("device"))
    nozzle_size = number(report.get("nozzle_diameter"))
    rows = []
    tool_ams_slot = None
    if x2d:
        label, data, source = x2d_active_tool(report)
        if label:
            packed_temp = number(data.get("temp"))
            temperature = ""
            if packed_temp is not None:
                current, target = int(packed_temp) & 0xFFFF, int(packed_temp) >> 16
                if current < 1000 and target < 1000:
                    temperature = f"  {current} → {target} °C"
            rows.append(("当前喷嘴", label + temperature, True))
        if source:
            rows.append(("当前料源", source, True))
            spool_code = number(data.get("snow"))
            if spool_code is not None:
                tool_ams_slot = divmod(int(spool_code), 256)
    ams_details = []
    if units:
        current = number(ams.get("tray_now"))
        for index, unit in enumerate(units, 1):
            unit_id = number(unit.get("id"))
            slots = []
            for tray in records(unit.get("tray")):
                slot_id = number(tray.get("id"))
                if slot_id is None:
                    continue
                if tool_ams_slot is not None:
                    active = tool_ams_slot == (unit_id, slot_id)
                else:
                    active = unit_id is not None and unit_id < 4 and slot_id < 4 and current == unit_id * 4 + slot_id
                slots.append((int(slot_id), tray, active))

            label = f"AMS {index}"
            available = width - text_width(label) - 2
            overview = ams_slot_summary(slots, available)
            temperature, humidity = (number(unit.get(key)) for key in ("temp", "humidity"))
            readings = [f"{temperature:g} °C"] if temperature is not None else []
            if humidity is not None:
                readings.append(f"湿度等级 {humidity:g}")
            status = "  ".join(readings)
            combined = f"{overview}  ·  {status}" if overview and status else overview or status
            if text_width(combined) <= available:
                overview = combined
            elif width >= 58 and status:
                ams_details.append((f"{label} 状态", status, False))
            if width >= 58:
                for slot_id, tray, active in slots:
                    slot_label = f"{slot_id + 1} 号槽"
                    if len(units) > 1:
                        slot_label = f"{index} · {slot_label}"
                    ams_details.append((f"{'› ' if active else '  '}{slot_label}",
                                        filament_description(tray, remaining=True), active))
            rows.append((label, overview or status or "已连接", any(active for _, _, active in slots)))
    elif "ams" in ams:
        rows.append(("AMS", "未连接", False))

    rows.append(("喷嘴直径", f"{nozzle_size:g} mm" if nozzle_size is not None and nozzle_size > 0 else "—", False))
    nozzle_info = records(mapping(device.get("nozzle")).get("info"))
    installed_sizes = [size for info in nozzle_info if (size := number(info.get("diameter"))) and size > 0]
    if len(installed_sizes) > 1:
        rows.append(("已装喷嘴", " / ".join(f"{size:g}" for size in installed_sizes) + " mm", False))
    for index, tray in enumerate(external, 1):
        if tray.get("tray_type"):
            rows.append((f"外置配置 {index}", filament_description(tray), False))
    rows.extend(ams_details)
    plate_code = mapping(device.get("plate")).get("cur_id")
    if plate_code:
        rows.append(("打印板编号", str(plate_code), False))
    return rows


def material_rows(monitor, color, width):
    rows = supply_rows(monitor.report, monitor.x2d, width)
    label_width = max(text_width(label) for label, _, _ in rows if not label.startswith("AMS "))
    visible = []
    for label, data, active in rows:
        gap = 2 if label.startswith("AMS ") else label_width - text_width(label) + 2
        visible.append((label + " " * gap + data, color | curses.A_BOLD if active else 0))
    return visible


def diagnostic_rows(monitor, warning):
    notices = alarm_rows(monitor.report)
    return [(event, warning if attention else 0) for event, attention in (*notices, *monitor.events)]


def trend_rows(monitor, now, width, palette):
    _, good, hot, warning = palette
    rows = []
    points = [value for received, value in monitor.eta if now - received <= JOB_TREND_SECONDS and value is not None]
    change = round(points[-1] - points[0]) if len(points) > 1 else 0
    drift = f"  {'推迟' if change > 0 else '提前'} {abs(change)}m" if change else ""
    side_by_side = width >= 64 and monitor.progress and points
    progress_width = (width - 3) // 2 if side_by_side else width
    eta_width = width - progress_width - 3 if side_by_side else width
    progress = sparkline(monitor.progress, progress_width - 10, now, JOB_TREND_SECONDS)
    eta = sparkline(monitor.eta, eta_width - 10 - text_width(drift), now, JOB_TREND_SECONDS, min_span=2)
    if progress and eta and side_by_side:
        return [(f"进度走势  {progress}   完工走势  {eta}{drift}", warning if change > 0 else good)]
    if progress:
        rows.append((f"进度走势  {progress}", good))
    if eta:
        rows.append((f"完工走势  {eta}{drift}", warning if change > 0 else hot))
    return rows


def panel(screen, y, x, width, height, title, rows, color):
    frame(screen, y, x, width, height, title, color)
    for row, (value, style) in enumerate(rows[:height - 2], start=y + 1):
        write(screen, row, x + 2, value, style, width - 4)


def compact_view(screen, width, available, monitor, now, palette, liveview, stale, alerts):
    border, good, hot, warning = palette
    title, camera = camera_rows(monitor.report, liveview, width, palette)
    show_bar = available >= len(camera) + len(alerts) + 3
    job = job_header_rows(monitor.report, width, palette, show_bar=show_bar, stale=stale)
    thermal = thermal_rows(monitor, now, width, hot)
    material = material_rows(monitor, good, width)
    diagnostics = diagnostic_rows(monitor, warning)
    rows = job + alerts + [(title, border | curses.A_BOLD)] + camera
    rows.extend(job_detail_rows(monitor, now, width, palette, charts=False, stale=stale))
    rows.extend(thermal + material + diagnostics)
    for y, (value, style) in enumerate(rows[:available], start=1):
        write(screen, y, 0, value, style, width)


def draw(screen, printer, interval, monitor, palette, liveview, *, refresh=True):
    height, columns = screen.getmaxyx()
    width = columns - 1
    footer = height - 1
    screen.erase()
    border, good, hot, warning = palette
    now = monotonic()
    age = max(0, int(now - monitor.seen)) if monitor.seen is not None else None
    stale = age is not None and (bool(monitor.error) or age > interval + 6)
    if monitor.error:
        connection, color = ("数据已过期" if age is not None else "连接失败"), warning
    elif age is not None and age > interval + 6:
        connection, color = "等待更新", warning
    elif age is None:
        connection, color = "连接中", border
    else:
        connection, color = "在线", good
    write(screen, 0, 1, "bambu-status", border | curses.A_BOLD)
    name = printer.name or printer.model or printer.host
    if age is not None:
        connection += f" {age}s {'未更新' if stale else '前'}"
    link_metrics = [connection, name]
    if printer.model and printer.model.casefold() not in name.casefold():
        link_metrics.append(printer.model)
    if printer.host != name:
        link_metrics.append(printer.host)
    if monitor.report.get("wifi_signal"):
        link_metrics.append(f"Wi-Fi {monitor.report['wifi_signal']}")
    write(screen, 0, 16, "  ·  ".join(link_metrics), color)
    if liveview.preparing:
        liveview_action = "取消"
    elif liveview.url:
        liveview_action = "停直播"
    elif source_available(liveview_address(monitor.report)):
        liveview_action = "直播"
    else:
        liveview_action = "直播状态"
    shortcuts = f"v {liveview_action}   d 设备   q 退出"
    write(screen, footer, 1, shortcuts, curses.A_BOLD)
    if monitor.updated is not None:
        metrics = [f"{monitor.updated:%H:%M:%S} 更新"]
        if width >= 73 and monitor.query_time is not None:
            metrics.extend((f"耗时 {monitor.query_time:.1f}s", f"间隔 {interval:g}s"))
        summary = "  ·  ".join(metrics)
        start = width - text_width(summary)
        if start > text_width(shortcuts) + 3:
            write(screen, footer, start, summary, curses.A_DIM)

    alerts = job_alert_rows(monitor, stale, warning)
    if height < 16 or width < 61:
        compact_view(screen, width, footer - 1, monitor, now, palette, liveview, stale, alerts)
        if refresh:
            screen.refresh()
        return

    stacked = width < 96
    gutter = 1
    right_width = width - width * 44 // 100 - gutter
    if not stacked:
        right_width = max(60, right_width)
    left_width = width - right_width - gutter
    right_x = left_width + gutter
    camera_width = width if stacked else right_width
    job_width = width if stacked else left_width
    camera_title, camera = camera_rows(monitor.report, liveview, camera_width - 4, palette)
    task = job_header_rows(monitor.report, job_width - 4, palette, stale=stale) + alerts
    task.extend(job_detail_rows(monitor, now, job_width - 4, palette, charts=True, stale=stale))
    top_height = len(task) + len(camera) + 4 if stacked else max(len(task), len(camera)) + 2
    # Keep all links visible when the active job becomes more verbose than the terminal.
    if top_height > footer - 4:
        compact_view(screen, width, footer - 1, monitor, now, palette, liveview, stale, alerts)
        if refresh:
            screen.refresh()
        return

    if stacked:
        panel(screen, 1, 0, width, len(task) + 2, "打印任务", task, border)
        panel(screen, len(task) + 3, 0, width, len(camera) + 2, camera_title, camera, border)
    else:
        panel(screen, 1, 0, left_width, top_height, "打印任务", task, border)
        panel(screen, 1, right_x, right_width, top_height, camera_title, camera, border)

    y = 1 + top_height
    available = footer - y
    diagnostics = diagnostic_rows(monitor, warning)
    hardware_stacked = width < 74
    material = material_rows(monitor, good, (width if hardware_stacked else right_width) - 4)
    thermal_width = width if hardware_stacked else left_width
    thermal = thermal_rows(monitor, now, thermal_width - 4, hot)
    hardware_height = (len(thermal) + len(material) + 4 if hardware_stacked
                       else max(len(thermal), len(material)) + 2)
    diagnostic_space = min(3, max(1, available - hardware_height)) if diagnostics and available >= 6 else 0
    hardware_space = available - diagnostic_space
    if not hardware_stacked and hardware_space >= 3:
        used = min(hardware_space, hardware_height)
        panel(screen, y, 0, left_width, used, "温度 / 风扇 · 10 分钟", thermal, hot)
        panel(screen, y, right_x, right_width, used, "耗材 / 喷嘴", material, good)
        y += used
    elif hardware_space >= 3:
        thermal_height = min(len(thermal) + 2, hardware_space)
        if thermal_height >= 6 and hardware_space - thermal_height == 2:
            thermal_height -= 1
        panel(screen, y, 0, width, thermal_height, "温度 / 风扇 · 10 分钟", thermal, hot)
        y += thermal_height
        if footer - diagnostic_space - y >= 3:
            material_height = min(len(material) + 2, footer - diagnostic_space - y)
            panel(screen, y, 0, width, material_height, "耗材 / 喷嘴", material, good)
            y += material_height
    if diagnostics and y < footer:
        if footer - y >= 3:
            panel(screen, y, 0, width, min(len(diagnostics) + 2, footer - y),
                  "诊断与事件", diagnostics, border)
        else:
            for row, (notice, style) in enumerate(diagnostics[:footer - y], start=y):
                prefix = "诊断  " if row == y else "      "
                write(screen, row, 2, prefix + notice, style, width - 4)

    if refresh:
        screen.refresh()


def draw_device_menu(screen, printer, devices, selected, border):
    height, columns = screen.getmaxyx()
    width = min(66, columns - 1)
    visible = min(len(devices), max(1, height - 4))
    first = max(0, min(selected - visible // 2, len(devices) - visible))
    menu_height = visible + 3
    y = max(0, (height - menu_height) // 2)
    x = max(0, (columns - width) // 2)

    for row in range(y, y + menu_height):
        write(screen, row, x, " " * width)
    frame(screen, y, x, width, menu_height, "设备选单", border)
    for row, device in enumerate(devices[first:first + visible]):
        style = curses.A_REVERSE | curses.A_BOLD if row + first == selected else 0
        if device is None:
            label = "配对新设备"
        else:
            current = device.serial == printer.serial
            host = printer.host if current else device.host
            name = device.name or device.model or host
            label = f"{'当前  ' if current else ''}{name}"
            if host != name:
                label += f"  ·  {host}"
        write(screen, y + 1 + row, x + 2, label, style, width - 4)
    hint = "↑↓ 移动   Enter 选择   d 返回" if width >= 36 else "↑↓  Enter  d 返回"
    write(screen, y + visible + 1, x + 2, hint, curses.A_DIM, width - 4)
    screen.refresh()


def dashboard(screen, printer, interval, updates, monitor, liveview, printers):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    palette = [0] * 4
    if curses.has_colors():
        try:
            curses.use_default_colors()
            background = -1
        except curses.error:
            background = curses.COLOR_BLACK
        for index, color in enumerate((curses.COLOR_CYAN, curses.COLOR_GREEN, curses.COLOR_YELLOW, curses.COLOR_MAGENTA), 1):
            curses.init_pair(index, color, background)
            palette[index - 1] = curses.color_pair(index)

    screen.timeout(250)
    devices = (*printers, None)
    selected = None
    while True:
        try:
            while True:
                current, sample, error, timestamp, received, query_time = updates.get_nowait()
                printer = current
                monitor.sample(sample, error, timestamp, received, query_time)
        except Empty:
            pass
        address = liveview_address(monitor.report)
        liveview.update(printer, address)
        draw(screen, printer, interval, monitor, palette, liveview, refresh=selected is None)
        if selected is not None:
            draw_device_menu(screen, printer, devices, selected, palette[0])
        key = screen.getch()
        if key in (ord("q"), ord("Q"), 3):
            return "quit", printer, None
        if selected is not None:
            if key in (ord("d"), ord("D"), 27):
                selected = None
            elif key in (curses.KEY_UP, curses.KEY_DOWN):
                selected = (selected + (1 if key == curses.KEY_DOWN else -1)) % len(devices)
            elif key in (curses.KEY_ENTER, 10, 13):
                choice = devices[selected]
                if choice is None:
                    return "pair", printer, None
                if choice.serial != printer.serial:
                    return "switch", printer, choice
                selected = None
            continue
        if key == 27:
            return "quit", printer, None
        if key in (ord("d"), ord("D")):
            selected = next((index for index, device in enumerate(printers) if device.serial == printer.serial), 0)
        if key in (ord("v"), ord("V")):
            if liveview.url or liveview.preparing:
                liveview.stop()
            else:
                liveview.start(printer, address)
