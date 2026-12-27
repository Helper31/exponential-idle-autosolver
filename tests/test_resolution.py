import os
import unittest

import cv2

from solver import get_button_point, locate_action_button, read_board

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestAdaptiveResolution(unittest.TestCase):
    def test_bundled_real_screenshots(self):
        for filename, expected_mode in (("expert.jpg", 6), ("hard.jpg", 2)):
            image = cv2.imread(os.path.join(ROOT, "images", filename))
            board = read_board(image)
            self.assertIsNotNone(board, filename)
            self.assertEqual(board[0], expected_mode, filename)
            self.assertEqual(len(board[1]), 37, filename)

            point = locate_action_button(image)
            self.assertIsNotNone(point, filename)
            height, width = image.shape[:2]
            self.assertAlmostEqual(point[0] / width, 0.442, delta=0.01)
            self.assertAlmostEqual(point[1] / height, 0.878, delta=0.01)

    def test_resized_screenshots(self):
        source = cv2.imread(os.path.join(ROOT, "images", "expert.jpg"))
        source_height, source_width = source.shape[:2]
        for width in (480, 540, 720, 900, 1200, 1440):
            height = round(source_height * width / source_width)
            interpolation = cv2.INTER_AREA if width < source_width else cv2.INTER_CUBIC
            image = cv2.resize(source, (width, height), interpolation=interpolation)

            board = read_board(image)
            self.assertIsNotNone(board, f"{width}x{height}")
            self.assertEqual(board[0], 6, f"{width}x{height}")
            self.assertEqual(len(board[1]), 37, f"{width}x{height}")

            point = get_button_point(image)
            self.assertAlmostEqual(point[0] / width, 0.442, delta=0.012)
            self.assertAlmostEqual(point[1] / height, 0.878, delta=0.012)


if __name__ == "__main__":
    unittest.main()
