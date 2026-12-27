"""Проверка ADB/телефона и понятные сообщения об ошибках для GUI и CLI."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass

from fast_input import _adb_path
from i18n import t

PACKAGE = "com.conicgames.exponentialidle"
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@dataclass(frozen=True)
class DeviceInfo:
    serial: str
    state: str
    details: str = ""


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    code: str
    title: str
    message: str
    serial: str | None = None


class AdbCommandError(RuntimeError):
    def __init__(self, message: str, code: str = "adb_error"):
        super().__init__(message)
        self.code = code


def adb_run(args: list[str], *, serial: str | None = None,
            timeout: float = 15.0) -> subprocess.CompletedProcess:
    """Запускает adb без мелькающего консольного окна."""
    env = os.environ.copy()
    if serial:
        env["ANDROID_SERIAL"] = serial
    try:
        return subprocess.run(
            [_adb_path(), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
            creationflags=_CREATE_NO_WINDOW,
        )
    except FileNotFoundError as exc:
        raise AdbCommandError(t("diag.adb_missing_message"), "adb_missing") from exc
    except subprocess.TimeoutExpired as exc:
        raise AdbCommandError(t("diag.adb_timeout_message", seconds=timeout), "adb_timeout") from exc
    except OSError as exc:
        raise AdbCommandError(t("diag.adb_start_failed_message", error=exc), "adb_start_failed") from exc


def parse_devices(output: str) -> list[DeviceInfo]:
    devices: list[DeviceInfo] = []
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("List of devices") or line.startswith("*"):
            continue
        words = line.split()
        if len(words) < 2:
            continue
        devices.append(DeviceInfo(words[0], words[1], " ".join(words[2:])))
    return devices


def diagnose_connection() -> CheckResult:
    """Поднимает adb-сервер и объясняет, почему телефон не готов к работе."""
    try:
        _adb_path()
    except FileNotFoundError:
        return CheckResult(False, "adb_missing", t("diag.adb_missing_title"), t("diag.adb_missing_message"))

    try:
        started = adb_run(["start-server"], timeout=25)
    except AdbCommandError as exc:
        return CheckResult(False, exc.code, t("diag.adb_start_title"), str(exc))

    if started.returncode != 0:
        details = (started.stderr or started.stdout or "").strip()
        return CheckResult(
            False, "adb_server_failed", t("diag.adb_start_title"),
            t("diag.server_failed_message", details=details[-500:]),
        )

    try:
        result = adb_run(["devices", "-l"], timeout=12)
    except AdbCommandError as exc:
        return CheckResult(False, exc.code, t("diag.no_response_title"), str(exc))

    devices = parse_devices(result.stdout)
    ready = [device for device in devices if device.state == "device"]

    if not ready:
        if not devices:
            return CheckResult(False, "no_device", t("diag.no_device_title"), t("diag.no_device_message"))

        states = {device.state for device in devices}
        if "unauthorized" in states:
            return CheckResult(
                False, "unauthorized", t("diag.unauthorized_title"), t("diag.unauthorized_message")
            )
        if "offline" in states:
            return CheckResult(False, "offline", t("diag.offline_title"), t("diag.offline_message"))
        if "no" in states:
            return CheckResult(
                False, "no_permissions", t("diag.no_permissions_title"), t("diag.no_permissions_message")
            )
        return CheckResult(
            False, "device_not_ready", t("diag.device_not_ready_title"),
            t("diag.device_not_ready_message", states=", ".join(sorted(states))),
        )

    chosen = ready[0]
    # Позволяет pure-python-adb выбрать именно это устройство, если их несколько.
    os.environ["ANDROID_SERIAL"] = chosen.serial
    return CheckResult(
        True, "ok", t("diag.connected_title"), t("diag.connected_message", serial=chosen.serial),
        chosen.serial,
    )


def check_screen_awake(serial: str) -> CheckResult:
    try:
        power = adb_run(["shell", "dumpsys", "power"], serial=serial, timeout=15).stdout
    except AdbCommandError as exc:
        return CheckResult(False, exc.code, t("diag.no_phone_title"), str(exc))

    awake = "mWakefulness=Awake" in power or "mScreenOn=true" in power or "Display Power: state=ON" in power
    asleep = "mWakefulness=Asleep" in power or "mWakefulness=Dozing" in power or "Display Power: state=OFF" in power
    if awake or not asleep:
        return CheckResult(True, "awake", t("diag.screen_awake_title"), t("diag.screen_awake_message"))
    return CheckResult(False, "screen_off", t("diag.screen_off_title"), t("diag.screen_off_message"))


def check_app_installed(serial: str) -> CheckResult:
    try:
        result = adb_run(["shell", "pm", "list", "packages", PACKAGE], serial=serial, timeout=15)
    except AdbCommandError as exc:
        return CheckResult(False, exc.code, t("diag.no_phone_title"), str(exc))
    if PACKAGE in result.stdout:
        return CheckResult(True, "app_installed", t("diag.app_installed_title"), t("diag.app_installed_message"))
    return CheckResult(
        False, "app_missing", t("diag.app_missing_title"),
        t("diag.app_missing_message", package=PACKAGE),
    )


def check_app_in_foreground(serial: str) -> CheckResult:
    try:
        result = adb_run(["shell", "dumpsys", "window"], serial=serial, timeout=15)
    except AdbCommandError as exc:
        return CheckResult(False, exc.code, t("diag.no_phone_title"), str(exc))
    text = result.stdout or ""
    # Если не удалось определить фокус — не мешаем пользователю, решит проверка поля.
    focus_lines = [line for line in text.splitlines() if "mCurrentFocus" in line or "mFocusedApp" in line]
    if focus_lines and PACKAGE not in "\n".join(focus_lines):
        return CheckResult(
            False, "game_not_foreground", t("diag.game_foreground_title"), t("diag.game_foreground_message")
        )
    return CheckResult(True, "foreground", t("diag.foreground_title"), t("diag.foreground_message"))


def launch_game(serial: str) -> CheckResult:
    try:
        result = adb_run(
            ["shell", "monkey", "-p", PACKAGE, "-c", "android.intent.category.LAUNCHER", "1"],
            serial=serial, timeout=20,
        )
    except AdbCommandError as exc:
        return CheckResult(False, exc.code, t("diag.launch_failed_title"), str(exc))
    if result.returncode != 0 or "No activities found" in (result.stdout + result.stderr):
        return CheckResult(
            False, "launch_failed", t("diag.launch_failed_title"), t("diag.launch_failed_message")
        )
    return CheckResult(True, "launched", t("diag.launched_title"), t("diag.launched_message"))
