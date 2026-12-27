"""Проверка ADB/телефона и понятные сообщения об ошибках для GUI и CLI."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass

from fast_input import _adb_path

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
        raise AdbCommandError(
            "ADB не найден. Переустановите программу или установите Android SDK "
            "Platform-Tools и добавьте adb.exe в PATH.",
            "adb_missing",
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise AdbCommandError(
            f"ADB не ответил за {timeout:.0f} секунд. Переподключите кабель USB "
            "и попробуйте ещё раз.",
            "adb_timeout",
        ) from exc
    except OSError as exc:
        raise AdbCommandError(f"Не удалось запустить ADB: {exc}", "adb_start_failed") from exc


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
        adb_path = _adb_path()
    except FileNotFoundError as exc:
        return CheckResult(False, "adb_missing", "ADB не найден", str(exc))

    try:
        started = adb_run(["start-server"], timeout=25)
    except AdbCommandError as exc:
        return CheckResult(False, exc.code, "Не удалось запустить ADB", str(exc))

    if started.returncode != 0:
        details = (started.stderr or started.stdout or "").strip()
        return CheckResult(
            False, "adb_server_failed", "Не удалось запустить ADB",
            "ADB-сервер не стартовал. Скорее всего, мешает другой процесс adb.exe "
            "или антивирус.\n\n" + details[-500:],
        )

    try:
        result = adb_run(["devices", "-l"], timeout=12)
    except AdbCommandError as exc:
        return CheckResult(False, exc.code, "ADB не отвечает", str(exc))

    devices = parse_devices(result.stdout)
    ready = [device for device in devices if device.state == "device"]

    if not ready:
        if not devices:
            return CheckResult(
                False, "no_device", "Телефон не подключён",
                "Подключите Android-телефон USB-кабелем (не только к зарядке).\n\n"
                "Как включить отладку по USB:\n"
                "1. Настройки → О телефоне → 7 раз нажмите на «Номер сборки».\n"
                "2. Настройки → Система / Для разработчиков → включите «Отладка по USB».\n"
                "3. Разблокируйте телефон и подтвердите запрос «Разрешить отладку с этого компьютера?».\n"
                "4. Проверьте подключение снова.",
            )

        states = {device.state for device in devices}
        if "unauthorized" in states:
            return CheckResult(
                False, "unauthorized", "Телефон не разрешил отладку",
                "На экране телефона должно появиться окно «Разрешить отладку по USB?».\n"
                "Поставьте галочку «Всегда разрешать с этого компьютера» и нажмите «Разрешить».\n\n"
                "Если окна нет:\n"
                "• выключите и снова включите «Отладка по USB»;\n"
                "• переподключите USB-кабель;\n"
                "• в «Для разработчиков» нажмите «Отозвать разрешения на отладку» и подключите кабель заново.",
            )
        if "offline" in states:
            return CheckResult(
                False, "offline", "Телефон в состоянии offline",
                "ADB видит телефон, но не может с ним связаться.\n"
                "Разблокируйте телефон, переподключите USB-кабель и выключите/включите "
                "«Отладка по USB». При необходимости перезагрузите телефон.",
            )
        if "no" in states:
            return CheckResult(
                False, "no_permissions", "Нет доступа к ADB",
                "На телефоне отклонили запрос отладки или не установлен драйвер ADB.\n"
                "Отзовите разрешения на отладку, переподключите кабель и снова нажмите «Разрешить».",
            )
        return CheckResult(
            False, "device_not_ready", "Телефон пока не готов",
            "Состояние устройства: " + ", ".join(sorted(states)) + ".\n"
            "Подождите загрузку телефона или переподключите USB-кабель.",
        )

    chosen = ready[0]
    # Позволяет pure-python-adb выбрать именно это устройство, если их несколько.
    os.environ["ANDROID_SERIAL"] = chosen.serial
    return CheckResult(
        True, "ok", "Телефон подключён",
        f"Устройство {chosen.serial} авторизовано и готово к работе.",
        chosen.serial,
    )


def check_screen_awake(serial: str) -> CheckResult:
    try:
        power = adb_run(["shell", "dumpsys", "power"], serial=serial, timeout=15).stdout
    except AdbCommandError as exc:
        return CheckResult(False, exc.code, "Нет связи с телефоном", str(exc))

    awake = "mWakefulness=Awake" in power or "mScreenOn=true" in power or "Display Power: state=ON" in power
    asleep = "mWakefulness=Asleep" in power or "mWakefulness=Dozing" in power or "Display Power: state=OFF" in power
    if awake or not asleep:
        return CheckResult(True, "awake", "Экран включён", "Экран телефона активен.")
    return CheckResult(
        False, "screen_off", "Экран телефона выключен",
        "Разблокируйте телефон и оставьте экран включённым. Во время фарма не давайте экрану гаснуть.",
    )


def check_app_installed(serial: str) -> CheckResult:
    try:
        result = adb_run(["shell", "pm", "list", "packages", PACKAGE], serial=serial, timeout=15)
    except AdbCommandError as exc:
        return CheckResult(False, exc.code, "Нет связи с телефоном", str(exc))
    if PACKAGE in result.stdout:
        return CheckResult(True, "app_installed", "Игра установлена", "Exponential Idle установлена.")
    return CheckResult(
        False, "app_missing", "Exponential Idle не установлена",
        f"На телефоне не найдена игра {PACKAGE}.\n"
        "Установите Exponential Idle из Google Play и откройте её хотя бы один раз.",
    )


def check_app_in_foreground(serial: str) -> CheckResult:
    try:
        result = adb_run(["shell", "dumpsys", "window"], serial=serial, timeout=15)
    except AdbCommandError as exc:
        return CheckResult(False, exc.code, "Нет связи с телефоном", str(exc))
    text = result.stdout or ""
    # Если не удалось определить фокус — не мешаем пользователю, решит проверка поля.
    focus_lines = [line for line in text.splitlines() if "mCurrentFocus" in line or "mFocusedApp" in line]
    if focus_lines and PACKAGE not in "\n".join(focus_lines):
        return CheckResult(
            False, "game_not_foreground", "Exponential Idle не открыта",
            "На телефоне откройте Exponential Idle и войдите в мини-игру:\n"
            "Награды (иконка подарка) → «Играть в векторную головоломку».\n\n"
            "Или нажмите кнопку «Открыть игру» в этом окне, а затем выберите головоломку.",
        )
    return CheckResult(True, "foreground", "Игра открыта", "Exponential Idle на переднем плане.")


def launch_game(serial: str) -> CheckResult:
    try:
        result = adb_run(
            ["shell", "monkey", "-p", PACKAGE, "-c", "android.intent.category.LAUNCHER", "1"],
            serial=serial, timeout=20,
        )
    except AdbCommandError as exc:
        return CheckResult(False, exc.code, "Не удалось открыть игру", str(exc))
    if result.returncode != 0 or "No activities found" in (result.stdout + result.stderr):
        return CheckResult(
            False, "launch_failed", "Не удалось открыть игру",
            "Exponential Idle не запустилась. Откройте её вручную с телефона.",
        )
    return CheckResult(True, "launched", "Игра запущена",
                       "Exponential Idle открыта. Выберите векторную головоломку на телефоне.")
