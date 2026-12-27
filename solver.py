import time
import cv2
import numpy as np

from android_connector import get_device, get_screenshot_cv
from fast_input import MonkeyInput
from image_processing import find_circles, sort_circles_to_grid, expert_colors
from tile import Tile, find_neighbours

neighbours_list = [find_neighbours(i) for i in range(0, 37)]

def build_solver_tables(mod: int):
    n = 37
    A = np.zeros((n, n), dtype=int)
    for j in range(n):
        for i in neighbours_list[j].get_all_indexes():
            A[i, j] = 1

    aug = np.hstack([A % mod, np.eye(n, dtype=int)])
    pivots = []
    row = 0

    for col in range(n):
        pivot_row = None
        for r in range(row, n):
            if aug[r, col] % mod != 0:
                pivot_row = r
                break
        if pivot_row is None:
            continue

        if pivot_row != row:
            aug[[row, pivot_row]] = aug[[pivot_row, row]]

        inv_val = pow(int(aug[row, col]), -1, mod)
        aug[row] = (aug[row] * inv_val) % mod

        for r in range(n):
            if r != row and aug[r, col] != 0:
                aug[r] = (aug[r] - aug[r, col] * aug[row]) % mod

        pivots.append(col)
        row += 1
        if row == n:
            break

    P = np.zeros((n, n), dtype=int)
    for r_idx, p_col in enumerate(pivots):
        P[p_col] = aug[r_idx, n:] % mod

    free_cols = [c for c in range(n) if c not in pivots]
    null_basis = []
    for f_col in free_cols:
        vec = np.zeros(n, dtype=int)
        vec[f_col] = 1
        for r_idx, p_col in enumerate(pivots):
            vec[p_col] = (-aug[r_idx, f_col]) % mod
        null_basis.append(vec)

    return P, null_basis

P2, NULL2 = build_solver_tables(2)
P3, NULL3 = build_solver_tables(3)

NULL2_COMBOS = [np.zeros(37, dtype=int)]
for v in NULL2:
    NULL2_COMBOS = [c for c in NULL2_COMBOS] + [(c + v) % 2 for c in NULL2_COMBOS]

NULL3_COMBOS = [np.zeros(37, dtype=int)]
for v in NULL3:
    new_combos = []
    for c in NULL3_COMBOS:
        for k in range(3):
            new_combos.append((c + k * v) % 3)
    NULL3_COMBOS = new_combos

def solve_puzzle_optimal(grid: list[Tile], max_color: int) -> list[tuple[int, int, int]]:
    state = np.array([t.color for t in grid], dtype=int)
    target = (-state) % max_color

    best_vector = None
    best_sum = 10**9

    if max_color == 2:
        base2 = (P2 @ (target % 2)) % 2
        for n2 in NULL2_COMBOS:
            cand = (base2 + n2) % 2
            s = int(cand.sum())
            if s < best_sum:
                best_sum = s
                best_vector = cand
    else:
        base2 = (P2 @ (target % 2)) % 2
        base3 = (P3 @ (target % 3)) % 3
        for n2 in NULL2_COMBOS:
            r2 = (base2 + n2) % 2
            for n3 in NULL3_COMBOS:
                r3 = (base3 + n3) % 3
                cand = (3 * r2 + 4 * r3) % 6
                s = int(cand.sum())
                if s < best_sum:
                    best_sum = s
                    best_vector = cand

    taps = []
    for idx, count in enumerate(best_vector):
        c = int(count)
        if c > 0:
            taps.append((grid[idx].x, grid[idx].y, c))
            for _ in range(c):
                for nb in neighbours_list[idx].get_all_indexes():
                    grid[nb].tap(max_color)

    return taps

def build_circle_masks(image_shape: tuple[int, int], circles: list[list]) -> list:
    cached = []
    for circle in circles:
        cx, cy, r = int(circle[0]), int(circle[1]), int(circle[2])
        y1, y2 = max(0, cy - r), min(image_shape[0], cy + r + 1)
        x1, x2 = max(0, cx - r), min(image_shape[1], cx + r + 1)
        roi_mask = np.zeros((y2 - y1, x2 - x1), np.uint8)
        cv2.circle(roi_mask, (cx - x1, cy - y1), r, 255, -1)
        cached.append((cx, cy, (slice(y1, y2), slice(x1, x2)), roi_mask))
    return cached

# Средняя яркость кружка для состояний 1..5 (BGR-серый).
# Значения сняты с реальных скриншотов 1080x2408 и 606x1280 и остаются пригодными
# для масштабированных кадров; соседние классы отличаются примерно на 13,
# поэтому классифицируем по ближайшему центру, а не округлением.
# Состояние 0 (стрелка вверх) особое: на обычном поле тёмный кружок ~28,
# а на экране победы ВСЕ кружки подсвечиваются до ~35. Поэтому всё, что
# темнее 37, считаем нулём: это покрывает и обычные тёмные плитки, и победу.
BRIGHTNESS_LEVELS = (28.0, 40.0, 53.5, 65.8, 79.1, 92.2)
SOLVED_PALETTE_LIMIT = 37.0
MAX_BRIGHTNESS_ERROR = 6.0


def detect_mode_and_grid_fast(image: np.ndarray, cached_masks: list,
                              mode: int | None = None) -> tuple[int, list[Tile]] | None:
    """Возвращает (max_color, grid) или None, если экран перекрыт/не тот экран.

    mode можно передать явно (2 или 6), чтобы не угадывать сложность по цветам:
    решённый Expert-экран состоит из одних тёмных кружков и похож на Hard.
    """
    grid = []
    detected_values = set()

    for cx, cy, (ys, xs), roi_mask in cached_masks:
        luminance = float(cv2.mean(image[ys, xs], mask=roi_mask)[0])
        if luminance < SOLVED_PALETTE_LIMIT:
            val = 0
        else:
            val = min(range(1, 6), key=lambda k: abs(luminance - BRIGHTNESS_LEVELS[k]))
            if abs(luminance - BRIGHTNESS_LEVELS[val]) > MAX_BRIGHTNESS_ERROR:
                return None

        detected_values.add(val)
        grid.append(Tile(cx, cy, val))

    if mode is None:
        mode = 2 if detected_values.issubset({0, 5}) else 6

    if mode == 2:
        if not detected_values.issubset({0, 5}):
            return None
        for tile in grid:
            tile.color = 1 if tile.color == 5 else 0
        return 2, grid

    if mode == 6:
        return 6, grid

    raise ValueError(f"Неизвестная сложность: {mode}")


def read_board(image: np.ndarray, mode: int | None = None) -> tuple[int, list[Tile]] | None:
    """Свежее распознавание поля: Hough-центры плавают на ~10 px в зависимости
    от стрелок, поэтому маски нужно строить заново для каждого кадра."""
    try:
        formatted_image, circles_list = find_circles(image)
        sorted_circles = sort_circles_to_grid(circles_list, formatted_image.shape[1])
    except RuntimeError:
        return None
    masks = build_circle_masks(image.shape[:2], sorted_circles)
    return detect_mode_and_grid_fast(image, masks, mode)


def locate_action_button(image: np.ndarray) -> tuple[int, int] | None:
    """Находит центр нижней кнопки («Я сдаюсь!» / «Отлично! Получено … звёзд.»).

    Кнопка — широкая невысокая рамка с закруглёнными углами в нижней части экрана.
    Ищем её связную компоненту по яркости относительно фона, поэтому координаты
    не зависят от разрешения и плотности экрана. Возвращает (x, y) для тапа.
    """
    if image.ndim == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image
    height, width = gray.shape[:2]
    y0 = int(height * 0.60)
    roi = gray[y0:]
    if roi.size == 0:
        return None

    # Рамка кнопки светлее тёмного фона примерно на 15-20 уровней.
    baseline = float(np.median(roi))
    mask = (roi > baseline + 6).astype(np.uint8)
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)

    best = None
    for i in range(1, count):
        x, y, box_w, box_h, area = map(int, stats[i])
        if box_w < width * 0.35:
            continue
        if box_h < height * 0.015 or box_h > height * 0.20:
            continue
        aspect = box_w / max(box_h, 1)
        if not (3.5 <= aspect <= 10.0):
            continue
        fill = area / max(box_w * box_h, 1)
        if fill > 0.25:  # рамка полая; сплошные панели и плашки не подходят
            continue
        center_x = (x + box_w / 2) / width
        center_y = (y0 + y + box_h / 2) / height
        if not (0.25 < center_x < 0.65 and center_y > 0.65):
            continue
        if best is None or box_w > best[0]:
            best = (box_w, x + box_w / 2, y0 + y + box_h / 2)

    if best is None:
        return None
    return int(round(best[1])), int(round(best[2]))


def get_button_point(image: np.ndarray) -> tuple[int, int]:
    """Центр кнопки из изображения, с запасным вариантом по относительным долям."""
    point = locate_action_button(image)
    if point is not None:
        return point
    height, width = image.shape[:2]
    return int(round(width * 0.442)), int(round(height * 0.883))


def format_eta(seconds: float) -> str:
    total_sec = max(0, int(round(seconds)))
    hours, rem = divmod(total_sec, 3600)
    mins, secs = divmod(rem, 60)
    if hours > 0:
        return f"~{hours}ч {mins:02d}м {secs:02d}с"
    return f"~{mins}м {secs:02d}с"

TAP_SETTLE = 0.12    # пауза после пачки тапов перед проверочным скриншотом
REWARD_SETTLE = 0.15 # пауза после нажатия кнопки награды до нового поля


def farm_by_stars(target_stars: int, mult: float = 1.0, log=print, stop_event=None, progress=None):
    """Фармит звёзды, пока не наберётся target_stars или не будет выставлен stop_event.

    log(msg) вызывается для каждой строки прогресса (GUI передаёт сюда очередь).
    Возвращает словарь с итогами: earned, rounds, elapsed, stopped.
    """
    earned_stars = 0.0
    round_num = 0
    farm_start = time.perf_counter()
    known_mode = None  # запоминаем сложность, чтобы решённый Expert не принять за Hard
    parsed = None
    awaiting_board = False  # уже нажали кнопку награды и ждём отрисовки нового поля
    button_point = None  # адаптивные координаты нижней кнопки под текущий экран
    controller = MonkeyInput()

    def stopped() -> bool:
        return stop_event is not None and stop_event.is_set()

    def pause(seconds: float):
        if stop_event is not None:
            stop_event.wait(seconds)
        else:
            time.sleep(seconds)

    try:
        controller.start()
        log("Monkey input готов: тапы идут без запуска `adb shell input` на каждый клик.")

        while earned_stars < target_stars and not stopped():
            start_time = time.perf_counter()
            if parsed is None:
                photo = get_screenshot_cv()
                parsed = read_board(photo, known_mode)
                if parsed is not None:
                    button_point = get_button_point(photo)
            if stopped():
                break

            if parsed is None:
                # Закрываем случайное всплывающее окно ("Вы уверены, что хотите сдаться?")
                log("[ВОССТАНОВЛЕНИЕ] Экран перекрыт или не распознан, нажимаю Назад...")
                get_device().shell("input keyevent 4")
                pause(0.25)
                parsed = None
                continue

            max_color, tile_grid = parsed
            if all(t.color == 0 for t in tile_grid):
                # Экран победы (кнопка «Отлично! Получено ... звёзд.») или старт с решённого поля.
                # Та же кнопка сразу выдаёт новое поле.
                if awaiting_board:
                    # Кадр оказался старым/промежуточным — не жмём кнопку второй раз.
                    pause(0.1)
                    parsed = None
                    continue
                controller.tap(*button_point)
                awaiting_board = True
                pause(REWARD_SETTLE)
                parsed = None
                continue

            awaiting_board = False
            known_mode = max_color
            mode_name = "Hard" if max_color == 2 else "Expert"
            reward = (14 if max_color == 2 else 25) * mult

            taps_list = solve_puzzle_optimal(tile_grid, max_color)
            unsolved = [(idx, t.color) for idx, t in enumerate(tile_grid) if t.color != 0]
            if unsolved:
                raise RuntimeError(f"Математическое решение не сошлось ({mode_name}): {unsolved}")

            if stopped():
                break

            total_taps = sum(t[2] for t in taps_list)
            if total_taps > 0:
                controller.tap_many(taps_list)
                pause(TAP_SETTLE)
                if stopped():
                    break

                # Проверяем перед нажатием кнопки награды, все ли стрелки встали вверх.
                verify_parsed = read_board(get_screenshot_cv(), known_mode)
                if verify_parsed is None or any(t.color != 0 for t in verify_parsed[1]):
                    # Не делаем лишний скриншот: уже есть свежий кадр с остатком — решаем его.
                    log("[ПОВТОР] Часть тапов не дошла, добиваю остаток...")
                    parsed = verify_parsed
                    continue

                round_num += 1
                earned_stars += reward
                elapsed = time.perf_counter() - start_time
                wall = time.perf_counter() - farm_start
                stars_per_sec = earned_stars / wall
                left_stars = max(0.0, target_stars - earned_stars)
                eta_str = format_eta(left_stars / stars_per_sec) if left_stars > 0 else "0м 00с"

                log(
                    f"Раунд {round_num} [{mode_name}]: {elapsed:.2f}с ({total_taps} тапов, "
                    f"{total_taps / max(elapsed, 1e-9):.0f} тап/с) | "
                    f"Накоплено: {earned_stars:.0f}/{target_stars} ★ | "
                    f"Скорость: {stars_per_sec:.1f} ★/с | Осталось: {eta_str}"
                )
                if progress is not None:
                    progress({
                        "earned": earned_stars,
                        "target": target_stars,
                        "rounds": round_num,
                        "round_elapsed": elapsed,
                        "taps": total_taps,
                        "mode": mode_name,
                        "session_elapsed": wall,
                        "session_rate": stars_per_sec,
                        "eta_seconds": (left_stars / stars_per_sec) if left_stars > 0 else 0.0,
                        "eta": eta_str,
                    })

            if earned_stars < target_stars:
                if stopped():
                    break
                controller.tap(*button_point)
                awaiting_board = True
                pause(REWARD_SETTLE)
                parsed = None

        elapsed = time.perf_counter() - farm_start
        cancelled = stopped() and earned_stars < target_stars
        if cancelled:
            log(f"Остановлено. Нафармлено: {earned_stars:.0f}/{target_stars} ★.")
        else:
            total_time = format_eta(elapsed).lstrip("~")
            log(
                f"\nЦель достигнута! Нафармлено {earned_stars:.0f} ★ за {round_num} раундов ({total_time}), "
                f"средняя скорость {earned_stars / max(elapsed, 1e-9):.1f} ★/с."
            )
        return {"earned": earned_stars, "rounds": round_num, "elapsed": elapsed,
                "stopped": cancelled, "target": target_stars}

    except KeyboardInterrupt:
        elapsed = time.perf_counter() - farm_start
        log(f"\nОстановлено вручную. Нафармлено: {earned_stars:.0f}/{target_stars} ★.")
        return {"earned": earned_stars, "rounds": round_num, "elapsed": elapsed,
                "stopped": True, "target": target_stars}
    finally:
        controller.stop()

if __name__ == "__main__":
    raw_stars = input("Сколько звёзд нужно нафармить? (Enter = 500): ").strip()
    target = int(raw_stars) if raw_stars.isdigit() and int(raw_stars) > 0 else 500

    raw_mult = input("Ваш множитель звёзд от dt (Enter = 1.0, если дают ровно 14 и 25 ★): ").strip().replace(",", ".")
    multiplier = float(raw_mult) if raw_mult else 1.0

    farm_by_stars(target, multiplier)
