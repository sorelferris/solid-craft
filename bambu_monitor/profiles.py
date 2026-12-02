"""Store locally paired printers without relying on another application."""

from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, replace
import fcntl
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile


class ProfileError(Exception):
    """A pairing could not be loaded, selected, or saved."""


@dataclass(frozen=True)
class Printer:
    host: str
    serial: str
    name: str
    model: str
    access_code: str = field(repr=False)
    fingerprint: str

    def __post_init__(self):
        fields = (self.host, self.serial, self.name, self.model, self.access_code, self.fingerprint)
        if not all(isinstance(value, str) for value in fields):
            raise ValueError("配对字段必须是字符串")
        if not self.host.strip() or not self.serial.strip() or not self.access_code.strip():
            raise ValueError("配对缺少地址、序列号或访问码")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", self.fingerprint):
            raise ValueError("设备证书指纹格式错误")


def config_path():
    root = os.environ.get("XDG_CONFIG_HOME")
    directory = Path(root) if root and Path(root).is_absolute() else Path.home() / ".config"
    return directory / "bambu-status" / "printers.json"


class Profiles:
    """The saved pairings and selection for this OS user."""

    def __init__(self, path: Path | None = None):
        self.path = config_path() if path is None else Path(path).expanduser()
        data = self._read()
        self.printers, self.selected = data["printers"], data["selected"]

    def _read(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("version") != 1:
                raise ValueError("配置格式不受支持")
            printers = {serial: Printer(**entry) for serial, entry in data["printers"].items()}
            if any(serial != printer.serial for serial, printer in printers.items()):
                raise ValueError("配对序列号不匹配")
            selected = data.get("selected", "")
            if selected not in printers:
                selected = next(iter(printers), "")
            return {"printers": printers, "selected": selected}
        except FileNotFoundError:
            return {"printers": {}, "selected": ""}
        except (OSError, UnicodeError, TypeError, ValueError, KeyError, AttributeError) as exc:
            raise ProfileError(f"无法读取配对配置 {self.path}（{type(exc).__name__}）") from exc

    def _write(self, data):
        payload = {
            "version": 1,
            "selected": data["selected"],
            "printers": {serial: asdict(printer) for serial, printer in data["printers"].items()},
        }
        temporary = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent, delete=False) as stream:
                temporary = Path(stream.name)
                os.fchmod(stream.fileno(), 0o600)
                json.dump(payload, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(self.path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    @contextmanager
    def _edit(self):
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            lock_path = self.path.with_suffix(self.path.suffix + ".lock")
            fd = os.open(lock_path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "w") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                data = self._read()
                yield data
                self._write(data)
        except OSError as exc:
            raise ProfileError(f"无法保存配对配置 {self.path}（{type(exc).__name__}）") from exc
        self.printers, self.selected = data["printers"], data["selected"]

    def remember(self, printer: Printer):
        with self._edit() as data:
            data["printers"][printer.serial] = printer
            data["selected"] = printer.serial

    def select(self, serial: str):
        with self._edit() as data:
            if serial not in data["printers"]:
                raise ProfileError("找不到该打印机的配对记录")
            data["selected"] = serial

    def forget(self, serial: str):
        with self._edit() as data:
            if data["printers"].pop(serial, None) is None:
                raise ProfileError("找不到该打印机的配对记录")
            if data["selected"] == serial:
                data["selected"] = next(iter(data["printers"]), "")

    def update_host(self, serial: str, new_host: str):
        with self._edit() as data:
            old_printer = data["printers"].get(serial)
            if old_printer is None:
                raise ProfileError("找不到该打印机的配对记录")
            data["printers"][serial] = replace(old_printer, host=new_host)
