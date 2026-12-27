"""Локализация интерфейса и сообщений: русский / English.

Текущий язык хранится в модуле; кнопка в GUI переключает его и перерисовывает окно.
"""

from __future__ import annotations

import json
import os

LANGUAGES = ("ru", "en")
_language = "ru"


def get_language() -> str:
    return _language


def set_language(language: str) -> None:
    global _language
    if language not in LANGUAGES:
        raise ValueError(f"Unsupported language: {language}")
    _language = language


def other_language(language: str | None = None) -> str:
    language = language or _language
    return "en" if language == "ru" else "ru"


def settings_path() -> str:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "ExponentialIdleAutoSolver", "settings.json")


def load_saved_language() -> str:
    """Загружает сохранённый выбор языка. При ошибке остаётся язык по умолчанию."""
    global _language
    try:
        with open(settings_path(), "r", encoding="utf-8") as handle:
            saved = json.load(handle).get("language")
        if saved in LANGUAGES:
            _language = saved
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return _language


def save_language(language: str | None = None) -> bool:
    """Сохраняет выбранный язык между запусками. Возвращает True при успехе."""
    if language is None:
        language = _language
    if language not in LANGUAGES:
        return False
    try:
        path = settings_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"language": language}, handle)
        return True
    except OSError:
        return False


def t(key: str, **kwargs) -> str:
    """Возвращает строку на текущем языке. Форматирует {placeholder}, если переданы kwargs."""
    ru, en = MESSAGES[key]
    text = en if _language == "en" else ru
    return text.format(**kwargs) if kwargs else text


# key: (русский, English)
MESSAGES: dict[str, tuple[str, str]] = {
    # ---------------------------------------------------------------- GUI
    "app.title": (
        "Exponential Idle — автосолвер векторной головоломки",
        "Exponential Idle — Vector Puzzle Auto-Solver",
    ),
    "app.subtitle": (
        "АВТОСОЛВЕР «ВЕКТОРНОЙ ГОЛОВОЛОМКИ»   •   Expert / Hard   •   v{version}",
        "VECTOR PUZZLE AUTO-SOLVER   •   Expert / Hard   •   v{version}",
    ),
    "app.hint": (
        "Перед стартом: Награды → Играть в векторную головоломку → Эксперт (25★) или Сложная (14★).",
        "Before starting: Rewards → Play Vector Puzzle → Expert (25★) or Hard (14★).",
    ),
    "app.window_error": ("Не удалось создать окно: {error}", "Could not create window: {error}"),
    "status.initial": ("Проверяю подключение…", "Checking connection…"),
    "detail.initial": (
        "Смотрю ADB, телефон, игру и поле головоломки…",
        "Inspecting ADB, phone, game and puzzle board…",
    ),
    "log.ui_error": ("[ОШИБКА ИНТЕРФЕЙСА] ", "[UI ERROR] "),
    "dialog.interface_error": ("Ошибка интерфейса", "Interface error"),
    "btn.check": ("Проверить", "Check"),
    "btn.open_game": ("Открыть игру", "Open game"),
    "btn.start": ("▶   СТАРТ", "▶   START"),
    "btn.stop": ("■   СТОП", "■   STOP"),
    "btn.clear_log": ("Очистить лог", "Clear log"),
    "btn.language": ("EN", "RU"),
    "menu.program": ("Программа", "Program"),
    "menu.check": ("Проверить подключение", "Check connection"),
    "menu.open_game": ("Открыть игру на телефоне", "Open game on phone"),
    "menu.exit": ("Выход", "Exit"),
    "menu.help": ("Справка", "Help"),
    "menu.adb_help": ("Как включить отладку по USB", "How to enable USB debugging"),
    "menu.about": ("О программе", "About"),
    "label.target": ("Сколько звёзд нафармить", "Stars to farm"),
    "label.mult": ("Множитель звёзд от dt", "Star multiplier from dt"),
    "label.mult_hint": (
        "1.0 — если дают ровно 25 ★ за Expert / 14 ★ за Hard",
        "1.0 — if exactly 25 ★ for Expert / 14 ★ for Hard are awarded",
    ),
    "label.rounds": ("РАУНДОВ", "ROUNDS"),
    "label.speed": ("СКОРОСТЬ", "SPEED"),
    "label.eta": ("ОСТАЛОСЬ", "REMAINING"),
    "label.log": ("ЖУРНАЛ", "LOG"),
    "status.farm_running": ("Фарм идёт", "Farming"),
    "status.farm_detail": (
        "Режим: {mode}  •  последний раунд: {elapsed:.2f} с, {taps} тапов",
        "Mode: {mode}  •  last round: {elapsed:.2f} s, {taps} taps",
    ),
    "status.speed_suffix": (" ★/с", " ★/s"),
    "status.zero_eta": ("0м 00с", "0m 00s"),
    "status.stopped_title": ("Остановлено", "Stopped"),
    "status.stopped_detail": (
        "Нафармлено {earned:.0f} ★ за {rounds} раундов. Можно продолжить, нажав «Старт».",
        "Farmed {earned:.0f} ★ in {rounds} rounds. Press Start to continue.",
    ),
    "status.done_title": ("Готово!", "Done!"),
    "status.done_detail": (
        "Нафармлено {earned:.0f} ★ за {rounds} раундов ({time}).",
        "Farmed {earned:.0f} ★ in {rounds} rounds ({time}).",
    ),
    "dialog.stopped_title": ("Фарм остановлен", "Farming stopped"),
    "dialog.stopped_message": (
        "Нафармлено {earned:.0f} ★ за {rounds} раундов.",
        "Farmed {earned:.0f} ★ in {rounds} rounds.",
    ),
    "dialog.done_title": ("Цель достигнута!", "Goal reached!"),
    "dialog.done_message": (
        "Нафармлено {earned:.0f} ★ за {rounds} раундов.\n"
        "Средняя скорость: {rate:.1f} ★/с.\n\n"
        "Скрипт остался на экране награды. При следующем запуске он сам нажмёт кнопку и продолжит.",
        "Farmed {earned:.0f} ★ in {rounds} rounds.\n"
        "Average speed: {rate:.1f} ★/s.\n\n"
        "The script is on the reward screen. On the next run it will press the button and continue automatically.",
    ),
    "dialog.target_invalid_title": ("Неверная цель", "Invalid target"),
    "dialog.target_invalid_message": (
        "Введите целое число звёзд больше нуля. Например: 500.",
        "Enter a whole number of stars greater than zero. Example: 500.",
    ),
    "dialog.mult_invalid_title": ("Неверный множитель", "Invalid multiplier"),
    "dialog.mult_invalid_message": (
        "Введите положительное число, например 1.0.",
        "Enter a positive number, for example 1.0.",
    ),
    "dialog.exit_title": ("Выход", "Exit"),
    "dialog.exit_question": (
        "Фарм ещё идёт. Остановить его и закрыть программу?",
        "Farming is still running. Stop it and close the program?",
    ),
    "dialog.adb_help_title": ("Как включить отладку по USB", "How to enable USB debugging"),
    "dialog.adb_help_body": (
        "1. На телефоне: Настройки → О телефоне → 7 раз нажмите «Номер сборки».\n"
        "2. Настройки → Система → Для разработчиков → включите «Отладка по USB».\n"
        "3. Подключите телефон USB-кабелем к компьютеру (режим передачи файлов).\n"
        "4. Разблокируйте телефон и подтвердите запрос «Разрешить отладку с этого компьютера?».\n"
        "5. В программе нажмите «Проверить». Если телефон авторизован — можно играть.\n\n"
        "Если компьютер не видит телефон: попробуйте другой USB-кабель или порт, "
        "включите «Отладка по USB (настройки безопасности)» / установите драйвер производителя.",
        "1. On the phone: Settings → About phone → tap Build number 7 times.\n"
        "2. Settings → System → Developer options → enable USB debugging.\n"
        "3. Connect the phone to the computer with a USB cable (file transfer mode).\n"
        "4. Unlock the phone and confirm “Allow USB debugging from this computer?”.\n"
        "5. Press Check in the program. If the phone is authorized, you can play.\n\n"
        "If the computer does not see the phone: try another USB cable or port, enable "
        "“USB debugging (Security settings)” or install the manufacturer's driver.",
    ),
    "dialog.about_title": ("О программе", "About"),
    "dialog.about_body": (
        "Exponential Idle — автосолвер векторной головоломки\nВерсия {version}\n\n"
        "OpenCV + линейная алгебра над GF(2)/GF(3) + быстрый ввод через Monkey.\n"
        "Проект не связан с Conic Games. Используйте на свой страх и риск.",
        "Exponential Idle — Vector Puzzle Auto-Solver\nVersion {version}\n\n"
        "OpenCV + linear algebra over GF(2)/GF(3) + fast input via Monkey.\n"
        "Not affiliated with Conic Games. Use at your own risk.",
    ),
    "status.checking_title": ("Проверка подключения…", "Checking connection…"),
    "status.checking_detail": (
        "Смотрю ADB, телефон, игру и поле головоломки…",
        "Inspecting ADB, phone, game and puzzle board…",
    ),
    "status.open_title": ("Открываю игру…", "Opening game…"),
    "status.open_detail": (
        "Отправляю команду запуска на телефон…",
        "Sending the launch command to the phone…",
    ),
    "status.starting_title": ("Запускаю фарм…", "Starting farming…"),
    "status.starting_detail": (
        "Проверяю подключение, экран и поле головоломки…",
        "Checking connection, screen and puzzle board…",
    ),
    "status.stopping_title": ("Останавливаю…", "Stopping…"),
    "status.stopping_detail": (
        "Жду завершения текущего шага (обычно до пары секунд)…",
        "Waiting for the current step to finish (usually a couple of seconds)…",
    ),
    "status.closing_title": ("Останавливаю и закрываю…", "Stopping and closing…"),
    "status.closing_detail": (
        "Жду, пока скрипт корректно завершит шаг…",
        "Waiting for the script to finish the current step cleanly…",
    ),
    "log.new_run": ("────────── Новый запуск ──────────", "────────── New run ──────────"),
    "log.stop_pressed": (
        "Нажата кнопка «Стоп»: завершаю текущий шаг…",
        "Stop pressed: finishing the current step…",
    ),
    "log.technical_error": ("[ТЕХНИЧЕСКАЯ ОШИБКА]\n", "[TECHNICAL ERROR]\n"),
    "status.ready_title": ("Всё готово", "All set"),
    "status.ready_detail": (
        "Телефон подключён, игра открыта, поле распознано. Можно нажимать «Старт».",
        "Phone connected, game open, board recognized. You can press Start.",
    ),
    "mode.expert": ("Эксперт", "Expert"),
    "mode.hard": ("Сложная", "Hard"),
    "mode.expert_stars": ("Эксперт (25★)", "Expert (25★)"),
    "mode.hard_stars": ("Сложная (14★)", "Hard (14★)"),
    "error.monkey_title": ("Не удалось запустить быстрый ввод", "Could not start fast input"),
    "error.monkey_message": (
        "Сервер ввода Monkey не запустился. Убедитесь, что телефон разблокирован, "
        "игра открыта, а USB-кабель надёжно подключён. Переподключите телефон и "
        "нажмите «Старт» ещё раз.\n\nТехнические детали: {error}",
        "The Monkey input server failed to start. Make sure the phone is unlocked, "
        "the game is open and the USB cable is securely connected. Reconnect the phone "
        "and press Start again.\n\nTechnical details: {error}",
    ),
    "error.connection_title": ("Связь с телефоном потеряна", "Phone connection lost"),
    "error.connection_message": (
        "Проверьте USB-кабель, разблокируйте телефон и убедитесь, что отладка по USB "
        "включена. Затем нажмите «Проверить подключение» и снова «Старт».\n\n"
        "Технические детали: {error}",
        "Check the USB cable, unlock the phone and make sure USB debugging is enabled. "
        "Then press Check connection and Start again.\n\nTechnical details: {error}",
    ),
    "error.unexpected_title": ("Неожиданная ошибка", "Unexpected error"),
    "error.unexpected_message": (
        "{type}: {error}\n\nПопробуйте переподключить телефон и запустить снова. "
        "Если ошибка повторяется — перезапустите программу.",
        "{type}: {error}\n\nTry reconnecting the phone and starting again. "
        "If the error repeats, restart the program.",
    ),
    # ------------------------------------------------------------ preflight
    "preflight.checking": ("Проверяю ADB и телефон…", "Checking ADB and phone…"),
    "preflight.phone_found": (
        "Телефон найден: {serial}. Проверяю экран и игру…",
        "Phone found: {serial}. Checking screen and game…",
    ),
    "preflight.screenshot": ("Получаю скриншот с телефона…", "Capturing phone screenshot…"),
    "preflight.screenshot_failed_title": (
        "Не удалось получить скриншот",
        "Could not capture screenshot",
    ),
    "preflight.screenshot_failed_message": (
        "Проверьте, что телефон разблокирован и USB-кабель не отключился. "
        "Затем нажмите «Проверить подключение».\n\nТехнические детали: {error}",
        "Make sure the phone is unlocked and the USB cable is connected. "
        "Then press Check connection.\n\nTechnical details: {error}",
    ),
    "preflight.resolution": (
        "Разрешение экрана: {width}×{height}. Распознаю поле…",
        "Screen resolution: {width}×{height}. Recognizing board…",
    ),
    "preflight.board_missing_title": (
        "Поле «Векторной головоломки» не найдено",
        "Vector Puzzle board not found",
    ),
    "preflight.board_missing_message": (
        "На телефоне откройте Exponential Idle → «Награды» (иконка подарка) → "
        "«Играть в векторную головоломку».\n\n"
        "Выберите сложность «Эксперт — 25 звёзд» или «Сложная — 14 звёзд» и не "
        "выключайте экран. После этого нажмите «Старт» ещё раз.",
        "On the phone open Exponential Idle → Rewards (gift icon) → Play Vector Puzzle.\n\n"
        "Select Expert — 25 stars or Hard — 14 stars and keep the screen on. "
        "Then press Start again.",
    ),
    "preflight.already_solved": (
        "На экране уже решённое поле — скрипт сам получит награду и начнёт новое.",
        "The board is already solved — the script will claim the reward and start a new one.",
    ),
    "preflight.board_ok": (
        "Поле распознано: {mode}. Всё готово к старту.",
        "Board recognized: {mode}. Ready to start.",
    ),
    # -------------------------------------------------------- diagnostics
    "diag.adb_missing_message": (
        "ADB не найден. Переустановите программу или установите Android SDK "
        "Platform-Tools и добавьте adb.exe в PATH.",
        "ADB was not found. Reinstall the program or install Android SDK "
        "Platform-Tools and add adb.exe to PATH.",
    ),
    "diag.adb_timeout_message": (
        "ADB не ответил за {seconds:.0f} секунд. Переподключите кабель USB и попробуйте ещё раз.",
        "ADB did not respond within {seconds:.0f} seconds. Reconnect the USB cable and try again.",
    ),
    "diag.adb_start_failed_message": ("Не удалось запустить ADB: {error}", "Could not start ADB: {error}"),
    "diag.adb_missing_title": ("ADB не найден", "ADB not found"),
    "diag.adb_start_title": ("Не удалось запустить ADB", "Could not start ADB"),
    "diag.server_failed_message": (
        "ADB-сервер не стартовал. Скорее всего, мешает другой процесс adb.exe "
        "или антивирус.\n\n{details}",
        "The ADB server did not start. Another adb.exe process or antivirus is probably "
        "interfering.\n\n{details}",
    ),
    "diag.no_response_title": ("ADB не отвечает", "ADB is not responding"),
    "diag.no_device_title": ("Телефон не подключён", "Phone not connected"),
    "diag.no_device_message": (
        "Подключите Android-телефон USB-кабелем (не только к зарядке).\n\n"
        "Как включить отладку по USB:\n"
        "1. Настройки → О телефоне → 7 раз нажмите на «Номер сборки».\n"
        "2. Настройки → Система / Для разработчиков → включите «Отладка по USB».\n"
        "3. Разблокируйте телефон и подтвердите запрос «Разрешить отладку с этого компьютера?».\n"
        "4. Проверьте подключение снова.",
        "Connect the Android phone with a USB cable (not just to a charger).\n\n"
        "How to enable USB debugging:\n"
        "1. Settings → About phone → tap “Build number” 7 times.\n"
        "2. Settings → System / Developer options → enable “USB debugging”.\n"
        "3. Unlock the phone and confirm “Allow USB debugging from this computer?”.\n"
        "4. Check the connection again.",
    ),
    "diag.unauthorized_title": ("Телефон не разрешил отладку", "Phone did not authorize debugging"),
    "diag.unauthorized_message": (
        "На экране телефона должно появиться окно «Разрешить отладку по USB?».\n"
        "Поставьте галочку «Всегда разрешать с этого компьютера» и нажмите «Разрешить».\n\n"
        "Если окна нет:\n"
        "• выключите и снова включите «Отладка по USB»;\n"
        "• переподключите USB-кабель;\n"
        "• в «Для разработчиков» нажмите «Отозвать разрешения на отладку» и подключите кабель заново.",
        "An “Allow USB debugging?” dialog should appear on the phone screen.\n"
        "Tick “Always allow from this computer” and press Allow.\n\n"
        "If there is no dialog:\n"
        "• turn “USB debugging” off and on again;\n"
        "• reconnect the USB cable;\n"
        "• in Developer options press “Revoke USB debugging authorizations” and reconnect.",
    ),
    "diag.offline_title": ("Телефон в состоянии offline", "Phone is offline"),
    "diag.offline_message": (
        "ADB видит телефон, но не может с ним связаться.\n"
        "Разблокируйте телефон, переподключите USB-кабель и выключите/включите "
        "«Отладка по USB». При необходимости перезагрузите телефон.",
        "ADB sees the phone but cannot communicate with it.\n"
        "Unlock the phone, reconnect the USB cable and toggle “USB debugging” off/on. "
        "Reboot the phone if necessary.",
    ),
    "diag.no_permissions_title": ("Нет доступа к ADB", "No ADB permission"),
    "diag.no_permissions_message": (
        "На телефоне отклонили запрос отладки или не установлен драйвер ADB.\n"
        "Отзовите разрешения на отладку, переподключите кабель и снова нажмите «Разрешить».",
        "The debugging request was declined on the phone, or the ADB driver is missing.\n"
        "Revoke USB debugging authorizations, reconnect the cable and press Allow again.",
    ),
    "diag.device_not_ready_title": ("Телефон пока не готов", "Phone is not ready yet"),
    "diag.device_not_ready_message": (
        "Состояние устройства: {states}.\nПодождите загрузку телефона или переподключите USB-кабель.",
        "Device state: {states}.\nWait for the phone to finish booting or reconnect the USB cable.",
    ),
    "diag.connected_title": ("Телефон подключён", "Phone connected"),
    "diag.connected_message": (
        "Устройство {serial} авторизовано и готово к работе.",
        "Device {serial} is authorized and ready.",
    ),
    "diag.no_phone_title": ("Нет связи с телефоном", "No connection to phone"),
    "diag.screen_awake_title": ("Экран включён", "Screen is on"),
    "diag.screen_awake_message": ("Экран телефона активен.", "The phone screen is active."),
    "diag.screen_off_title": ("Экран телефона выключен", "Phone screen is off"),
    "diag.screen_off_message": (
        "Разблокируйте телефон и оставьте экран включённым. Во время фарма не давайте экрану гаснуть.",
        "Unlock the phone and keep the screen on. Prevent it from turning off while farming.",
    ),
    "diag.app_installed_title": ("Игра установлена", "Game installed"),
    "diag.app_installed_message": ("Exponential Idle установлена.", "Exponential Idle is installed."),
    "diag.app_missing_title": ("Exponential Idle не установлена", "Exponential Idle is not installed"),
    "diag.app_missing_message": (
        "На телефоне не найдена игра {package}.\n"
        "Установите Exponential Idle из Google Play и откройте её хотя бы один раз.",
        "The game {package} was not found on the phone.\n"
        "Install Exponential Idle from Google Play and open it at least once.",
    ),
    "diag.game_foreground_title": ("Exponential Idle не открыта", "Exponential Idle is not open"),
    "diag.game_foreground_message": (
        "На телефоне откройте Exponential Idle и войдите в мини-игру:\n"
        "Награды (иконка подарка) → «Играть в векторную головоломку».\n\n"
        "Или нажмите кнопку «Открыть игру» в этом окне, а затем выберите головоломку.",
        "On the phone open Exponential Idle and enter the minigame:\n"
        "Rewards (gift icon) → Play Vector Puzzle.\n\n"
        "Or press the Open game button in this window, then select the puzzle.",
    ),
    "diag.foreground_title": ("Игра открыта", "Game is open"),
    "diag.foreground_message": (
        "Exponential Idle на переднем плане.",
        "Exponential Idle is in the foreground.",
    ),
    "diag.launch_failed_title": ("Не удалось открыть игру", "Could not open the game"),
    "diag.launch_failed_message": (
        "Exponential Idle не запустилась. Откройте её вручную с телефона.",
        "Exponential Idle did not launch. Open it manually on the phone.",
    ),
    "diag.launched_title": ("Игра запущена", "Game launched"),
    "diag.launched_message": (
        "Exponential Idle открыта. Выберите векторную головоломку на телефоне.",
        "Exponential Idle is open. Select the Vector Puzzle on the phone.",
    ),
    # ---------------------------------------------------------------- solver
    "solver.monkey_ready": (
        "Monkey input готов: тапы идут без запуска `adb shell input` на каждый клик.",
        "Monkey input is ready: taps no longer spawn `adb shell input` on every click.",
    ),
    "solver.recovery": (
        "[ВОССТАНОВЛЕНИЕ] Экран перекрыт или не распознан, нажимаю Назад...",
        "[RECOVERY] Screen is covered or not recognized, pressing Back...",
    ),
    "solver.solve_failed": (
        "Математическое решение не сошлось ({mode}): {unsolved}",
        "Mathematical solution did not converge ({mode}): {unsolved}",
    ),
    "solver.retry": (
        "[ПОВТОР] Часть тапов не дошла, добиваю остаток...",
        "[RETRY] Some taps were not delivered, finishing the remainder...",
    ),
    "solver.round_log": (
        "Раунд {round} [{mode}]: {elapsed:.2f}с ({taps} тапов, {tps:.0f} тап/с) | "
        "Накоплено: {earned:.0f}/{target} ★ | Скорость: {speed:.1f} ★/с | Осталось: {eta}",
        "Round {round} [{mode}]: {elapsed:.2f}s ({taps} taps, {tps:.0f} taps/s) | "
        "Farmed: {earned:.0f}/{target} ★ | Speed: {speed:.1f} ★/s | Remaining: {eta}",
    ),
    "solver.stopped_log": (
        "Остановлено. Нафармлено: {earned:.0f}/{target} ★.",
        "Stopped. Farmed: {earned:.0f}/{target} ★.",
    ),
    "solver.goal_log": (
        "\nЦель достигнута! Нафармлено {earned:.0f} ★ за {rounds} раундов ({time}), "
        "средняя скорость {rate:.1f} ★/с.",
        "\nGoal reached! Farmed {earned:.0f} ★ in {rounds} rounds ({time}), "
        "average speed {rate:.1f} ★/s.",
    ),
    "solver.manual_stop_log": (
        "\nОстановлено вручную. Нафармлено: {earned:.0f}/{target} ★.",
        "\nStopped manually. Farmed: {earned:.0f}/{target} ★.",
    ),
    "solver.prompt_target": (
        "Сколько звёзд нужно нафармить? (Enter = 500): ",
        "How many stars should be farmed? (Enter = 500): ",
    ),
    "solver.prompt_mult": (
        "Ваш множитель звёзд от dt (Enter = 1.0, если дают ровно 14 и 25 ★): ",
        "Your star multiplier from dt (Enter = 1.0 if exactly 14 and 25 ★ are awarded): ",
    ),
    # ------------------------------------------------- technical dependencies
    "fast_input.adb_missing": (
        "adb не найден. Укажите путь в переменной окружения ADB.",
        "adb was not found. Specify the path in the ADB environment variable.",
    ),
    "fast_input.start_failed": (
        "Monkey-сервер не запустился: {error}",
        "The Monkey server failed to start: {error}",
    ),
    "fast_input.bad_reply": (
        "Monkey вернул неожиданный ответ: {reply!r}",
        "Monkey returned an unexpected reply: {reply!r}",
    ),
    "connector.device_not_found": (
        "Android-устройство не найдено. Подключите телефон по USB, включите отладку по USB "
        "и проверьте `adb devices`.",
        "No Android device found. Connect the phone via USB, enable USB debugging and check `adb devices`.",
    ),
    "connector.device_disconnected": (
        "Устройство {serial} не найдено. Переподключите кабель USB.",
        "Device {serial} was not found. Reconnect the USB cable.",
    ),
    "connector.bad_screenshot": (
        "Не удалось декодировать скриншот с устройства.",
        "Could not decode the screenshot from the device.",
    ),
}
