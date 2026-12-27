import random
import unittest

from solver import neighbours_list, solve_puzzle_optimal
from tile import Tile


def solved(tiles: list[Tile]) -> bool:
    return all(tile.color == 0 for tile in tiles)


class TestNeighbours(unittest.TestCase):
    def test_neighbour_links_are_symmetric(self):
        for index, neighbours in enumerate(neighbours_list):
            affected = neighbours.get_all_indexes()
            self.assertEqual(len(affected), len(set(affected)), f"tile {index}: {affected}")
            self.assertIn(len(affected), (4, 5, 7), f"tile {index}: {affected}")
            self.assertIn(index, affected)
            for other in affected:
                self.assertIn(index, neighbours_list[other].get_all_indexes())


def random_reachable_board(rng: random.Random, max_color: int) -> list[Tile]:
    """Случайное решаемое поле: хаотично нажимаем на решённое поле."""
    state = [0] * 37
    for _ in range(rng.randrange(1, 80)):
        index = rng.randrange(37)
        for neighbour in neighbours_list[index].get_all_indexes():
            state[neighbour] = (state[neighbour] + 1) % max_color
    return [Tile(i, i, color) for i, color in enumerate(state)]


class TestSolver(unittest.TestCase):
    def test_solved_board_needs_no_taps(self):
        for max_color in (2, 6):
            grid = [Tile(i, i, 0) for i in range(37)]
            self.assertEqual(solve_puzzle_optimal(grid, max_color), [])
            self.assertTrue(solved(grid))

    def test_hard_random_boards(self):
        rng = random.Random(12345)
        for _ in range(100):
            grid = random_reachable_board(rng, 2)
            taps = solve_puzzle_optimal(grid, 2)
            self.assertTrue(solved(grid))
            self.assertTrue(all(0 < count < 2 for _, _, count in taps))
            self.assertEqual(len({(x, y) for x, y, _ in taps}), len(taps))

    def test_expert_random_boards(self):
        rng = random.Random(2026)
        for _ in range(25):
            grid = random_reachable_board(rng, 6)
            colors = [tile.color for tile in grid]
            taps = solve_puzzle_optimal(grid, 6)
            self.assertTrue(solved(grid))

            # Независимо проверяем, что тапы действительно приводят поле к нулям.
            state = colors[:]
            for x, _, count in taps:
                self.assertTrue(0 < count < 6)
                self.assertIn(x, range(37))
                for _ in range(count):
                    for index in neighbours_list[x].get_all_indexes():
                        state[index] = (state[index] + 1) % 6
            self.assertEqual(state, [0] * 37)


if __name__ == "__main__":
    unittest.main()
