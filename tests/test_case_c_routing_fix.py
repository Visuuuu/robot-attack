import contextlib
import io
import unittest
from scenarios.abc import run_case_c
from experiments.diagnose_case_c import find_wait_cycles


class TestCaseCRoutingFix(unittest.TestCase):
    def run_seed(self, seed):
        with contextlib.redirect_stdout(io.StringIO()):
            return run_case_c(seed=seed)

    def test_known_target_is_not_entered_during_routing(self):
        # Seed 10 previously raised: invalid move R4 -> target (4,4).
        robots, engine, grid, target = self.run_seed(10)
        for robot in robots:
            self.assertNotEqual(robot.get_position(), target.get_position())

    def test_all_twenty_seeds_avoid_invalid_moves(self):
        # Checks movement safety only, NOT successful surrounding.
        for seed in range(20):
            robots, engine, grid, target = self.run_seed(seed)
            occupied = [robot.get_position() for robot in robots]
            self.assertEqual(len(occupied), len(set(occupied)))
            self.assertNotIn(target.get_position(), occupied)

    def test_previous_successful_seed_still_finishes(self):
        robots, engine, grid, target = self.run_seed(17)
        required = set(target.get_surrounding_positions(grid))
        actual = {robot.get_position() for robot in robots}
        self.assertEqual(required, actual)

    def test_previous_deadlock_seed_recovers(self):
        robots, engine, grid, target = self.run_seed(5)
        cycles = find_wait_cycles(robots)
        self.assertEqual(cycles, [])
        self.assertEqual(set(target.get_surrounding_positions(grid)),
                         {robot.get_position() for robot in robots})


if __name__ == '__main__':
    unittest.main()
