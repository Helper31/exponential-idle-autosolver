"""Быстрая отправка тапов на Android через сетевой протокол Monkey.

Обычный `adb shell input tap` запускает JVM на каждый тап (~80-110 мс).
Monkey с `--port` один раз поднимает процесс и принимает команды
`touch down x y` / `touch up x y` по TCP. Один тап стоит ~1-5 мс.
"""

import os
import shutil
import socket
import subprocess
import sys
import time


def _find_adb() -> str:
    bundle_dir = getattr(sys, "_MEIPASS", "")
    candidates = [
        os.environ.get("ADB"),
        os.path.join(bundle_dir, "platform-tools", "adb.exe") if bundle_dir else None,
        os.path.join(os.path.dirname(sys.executable), "platform-tools", "adb.exe"),
        shutil.which("adb"),
        r"C:\platform-tools\adb.exe",
        os.path.expanduser(r"~\AppData\Local\Android\Sdk\platform-tools\adb.exe"),
    ]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    raise FileNotFoundError("adb не найден. Укажите путь в переменной окружения ADB.")


ADB_PATH: str | None = None
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _adb_path() -> str:
    """Ленивый поиск adb: импорт модуля не требует установленного adb."""
    global ADB_PATH
    if ADB_PATH is None:
        ADB_PATH = _find_adb()
    return ADB_PATH


class MonkeyInput:
    """Один долгоживущий Monkey-сервер на всё время фарма."""

    def __init__(self, port: int = 1080):
        self.port = port
        self._proc = None
        self._sock = None
        self._io = None

    def _adb(self, *args: str):
        try:
            return subprocess.run(
                [_adb_path(), *args],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
                creationflags=_CREATE_NO_WINDOW,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None

    def start(self, timeout: float = 5.0):
        if self._sock is not None:
            return self

        # Убираем возможный хвост от прошлого запуска.
        self._adb("shell", "pkill -f com.android.commands.monkey")
        self._adb("forward", "--remove", f"tcp:{self.port}")
        self._adb("forward", f"tcp:{self.port}", f"tcp:{self.port}")
        self._proc = subprocess.Popen(
            [_adb_path(), "shell", "monkey", "--port", str(self.port)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_CREATE_NO_WINDOW,
        )

        deadline = time.monotonic() + timeout
        last_error = None
        while time.monotonic() < deadline:
            sock = None
            try:
                sock = socket.create_connection(("127.0.0.1", self.port), timeout=0.5)
                sock.settimeout(1.0)
                io = sock.makefile("rwb", buffering=0)
                # getvar ничего не нажимает и отвечает "OK:...", когда сервер готов.
                # Пока сервер не поднялся, adb forward отдаёт EOF/таймаут.
                io.write(b"getvar build.type\n")
                if io.readline().startswith(b"OK"):
                    self._sock, self._io = sock, io
                    return self
                sock.close()
            except OSError as exc:
                last_error = exc
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass
            time.sleep(0.05)

        self.stop()
        raise RuntimeError(f"Monkey-сервер не запустился: {last_error}")

    def _check_ok(self, reply: bytes):
        if reply.strip() != b"OK":
            raise RuntimeError(f"Monkey вернул неожиданный ответ: {reply!r}")

    def tap(self, x: int, y: int, count: int = 1):
        for _ in range(count):
            self._io.write(f"touch down {x} {y}\n".encode("ascii"))
            self._check_ok(self._io.readline())
            self._io.write(f"touch up {x} {y}\n".encode("ascii"))
            self._check_ok(self._io.readline())

    def tap_many(self, taps: list[tuple[int, int, int]], pipeline: bool = True):
        """taps: [(x, y, count), ...]. При pipeline не ждём ответ на каждый тап."""
        lines = []
        for x, y, count in taps:
            for _ in range(count):
                lines.append(f"touch down {x} {y}\n")
                lines.append(f"touch up {x} {y}\n")
        if not lines:
            return
        if not pipeline:
            for line in lines:
                self._io.write(line.encode("ascii"))
                self._check_ok(self._io.readline())
            return

        self._io.write("".join(lines).encode("ascii"))
        for _ in lines:
            self._check_ok(self._io.readline())

    def stop(self):
        if self._io is not None:
            try:
                self._io.write(b"quit\n")
            except OSError:
                pass
            self._io = None
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        if self._proc is not None:
            try:
                self._proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self._proc.terminate()
                try:
                    self._proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    self._proc.kill()
            self._proc = None
        self._adb("shell", "pkill -f com.android.commands.monkey")
        self._adb("forward", "--remove", f"tcp:{self.port}")

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc, tb):
        self.stop()
