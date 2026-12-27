"""Ленивое ADB-подключение к телефону и базовые команды.

Импорт модуля не требует запущенного adb или подключённого телефона — это
позволяет тестировать математику решателя без устройства.
"""

import os

import cv2
import numpy as np
from ppadb.client import Client as AdbClient

_client = None
_device = None


def reset_connection():
    """Сбросить кэш подключения (например, перед новой проверкой устройства)."""
    global _client, _device
    _client = None
    _device = None


def get_device():
    """Первый девайс из `adb devices`. Подключение создаётся при первом вызове."""
    global _client, _device
    if _device is None:
        if _client is None:
            _client = AdbClient(host="127.0.0.1", port=5037)
        devices = _client.devices()
        if not devices:
            raise RuntimeError(
                "Android-устройство не найдено. Подключите телефон по USB, "
                "включите отладку по USB и проверьте `adb devices`."
            )
        wanted = os.environ.get("ANDROID_SERIAL")
        if wanted:
            for candidate in devices:
                if candidate.serial == wanted:
                    _device = candidate
                    break
            if _device is None:
                raise RuntimeError(f"Устройство {wanted} не найдено. Переподключите кабель USB.")
        else:
            _device = devices[0]
    return _device


def get_screenshot_cv() -> np.ndarray:
    raw = get_device().screencap()
    img_array = np.frombuffer(raw, np.uint8)
    image = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError("Не удалось декодировать скриншот с устройства.")
    return image


def tap_screen(x: int, y: int):
    get_device().shell(f"input tap {x} {y}")


def tap_batch(taps: list[tuple[int, int, int]], delay: float = 0.01):
    """Медленный запасной вариант через `adb shell input tap`."""
    commands = []
    for x, y, count in taps:
        for _ in range(count):
            commands.append(f"input tap {x} {y}")
            if delay > 0:
                commands.append(f"sleep {delay}")
    if commands:
        get_device().shell("; ".join(commands))


def restart_game():
    """Нажимает нижнюю кнопку «Я сдаюсь!» / «Отлично! Получено ... звёзд.».

    Точка нажатия определяется по текущему скриншоту, поэтому не зависит от разрешения.
    """
    from solver import get_button_point

    x, y = get_button_point(get_screenshot_cv())
    get_device().shell(f"input tap {x} {y}")
