
import unittest

from simulation.world import Grid
from simulation.world import Target


class TestGridAndTarget(unittest.TestCase):

    def test_grid_size(self):
        grid = Grid(7, 7)

        self.assertEqual(grid.length, 7)
        self.assertEqual(grid.breadth, 7)

    def test_valid_position(self):
        grid = Grid(7, 7)

        result = grid.is_valid_position(4, 4)

        self.assertTrue(result)

    def test_invalid_position(self):
        grid = Grid(7, 7)

        result = grid.is_valid_position(0, 4)

        self.assertFalse(result)

    def test_invalid_grid_size(self):

        with self.assertRaises(ValueError):
            Grid(0, 7)

    def test_interior_neighbors(self):
        grid = Grid(7, 7)

        neighbors = grid.get_neighbors(4, 4)

        expected = [
            (3, 4),
            (5, 4),
            (4, 3),
            (4, 5)
        ]

        self.assertEqual(neighbors, expected)

    def test_corner_neighbors(self):
        grid = Grid(7, 7)

        neighbors = grid.get_neighbors(1, 1)

        expected = [(2, 1), (1, 2)]

        self.assertEqual(neighbors, expected)

    def test_target_position(self):
        target = Target(4, 4)

        self.assertEqual(target.get_position(), (4, 4))

    def test_target_surrounding_positions(self):
        grid = Grid(7, 7)
        target = Target(4, 4)

        positions = target.get_surrounding_positions(grid)

        self.assertEqual(len(positions), 4)


if __name__ == "__main__":
    unittest.main()
