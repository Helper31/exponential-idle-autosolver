import cv2
import numpy as np

from tile import Tile

hard_colors = {
    (30.0, 30.0, 30.0): 0,
    (90.0, 90.0, 90.0): 1
}

expert_colors = {
    (30.0, 30.0, 30.0): 0,
    (40.0, 40.0, 40.0): 1,
    (50.0, 50.0, 50.0): 2,
    (70.0, 70.0, 70.0): 3,
    (80.0, 80.0, 80.0): 4,
    (90.0, 90.0, 90.0): 5
}


def find_circles(image: np.ndarray) -> tuple[np.ndarray, list[list]]:
    y, x, _ = image.shape
    scale = x / 720.0  # Для 1080px коэффициент равен 1.5

    image = cv2.medianBlur(image, 1)
    gray_image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    min_dist = int(round(45 * scale))    # ~68 px
    min_radius = int(round(40 * scale))  # ~60 px
    max_radius = int(round(46 * scale))  # ~69 px

    circles = cv2.HoughCircles(
        gray_image,
        cv2.HOUGH_GRADIENT,
        1,
        min_dist,
        param1=10,
        param2=29,
        minRadius=min_radius,
        maxRadius=max_radius
    )

    if circles is None:
        raise RuntimeError(
            f"Кружки не найдены на экране {x}x{y}. "
            f"Проверьте, что в images/screen.jpg открыт режим Arrow Puzzle (стрелки, тёмная тема)."
        )

    circles = np.uint16(np.around(circles))[0].tolist()
    return image, circles


def sort_circles_to_grid(circles: list[list], screen_width: int = 1080) -> list[list]:
    if len(circles) != 37:
        raise RuntimeError(f"Найдено {len(circles)} кружков вместо 37. Проверьте скриншот.")

    # Сортируем все 37 кружков слева направо по координате X
    by_x = sorted(circles, key=lambda p: int(p[0]))

    # В правильном шестиугольнике ровно 7 вертикальных столбцов размером 4, 5, 6, 7, 6, 5, 4
    col_sizes = [4, 5, 6, 7, 6, 5, 4]
    sorted_circles = []
    idx = 0

    for size in col_sizes:
        col = by_x[idx : idx + size]
        # Внутри каждого столбца сортируем сверху вниз по координате Y
        col_sorted = sorted(col, key=lambda p: int(p[1]))
        sorted_circles.extend(col_sorted)
        idx += size

    return sorted_circles


def get_grid_with_colors(image: np.ndarray, circles: list[list], mode: int) -> list[Tile]:
    grid = []
    colors = hard_colors if mode == 2 else expert_colors

    for i, circle in enumerate(circles):
        circle_img = np.zeros((image.shape[0], image.shape[1]), np.uint8)
        cv2.circle(circle_img, (int(circle[0]), int(circle[1])), int(circle[2]), (255, 255, 255), -1)

        color = cv2.mean(image, mask=circle_img)[:3]
        color = tuple(round(val, -1) for val in color)
        color = (70.0, 70.0, 70.0) if color == (60.0, 60.0, 60.0) else color

        if color not in colors:
            raise KeyError(
                f"Неизвестный цвет кружка #{i}: {color}. "
                f"Убедитесь, что выбрана правильная сложность (mode={mode}) и стандартная тёмная тема без ночного режима."
            )

        grid.append(Tile(int(circle[0]), int(circle[1]), colors[color]))
        cv2.circle(image, (int(circle[0]), int(circle[1])), int(circle[2]), (0, 255, 0), 2)
        cv2.putText(image, f"{i}", (int(circle[0]) - 13, int(circle[1]) + 10), 2, 1, (255, 255, 255))

    return grid


if __name__ == "__main__":
    photo = cv2.imread("images/screen.jpg")
    formatted_image, circles_list = find_circles(photo)
    print(f"Найдено кружков: {len(circles_list)}")
    sorted_circles_list = sort_circles_to_grid(circles_list, formatted_image.shape[1])
    colors_list = get_grid_with_colors(formatted_image, sorted_circles_list, 6)
    for i, tile in enumerate(colors_list):
        print(i, tile)
