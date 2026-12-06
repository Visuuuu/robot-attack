import unittest

from scenarios.abc import run_case_c
from simulation.search import CaseCRobot


class TestCaseC(unittest.TestCase):

    def test_robot_initially_knows_only_own_position(self):
        robot = CaseCRobot("R1", 5, 7)
        self.assertEqual(robot.known_start_positions, {"R1": (5, 7)})
        self.assertIsNone(robot.target_position)

    def test_known_positions_are_learned_from_messages(self):
        robots, engine, grid, target = run_case_c(seed=17)
        expected = {}
        for robot in robots:
            expected[robot.robot_id] = robot.known_start_positions[robot.robot_id]
        for robot in robots:
            self.assertEqual(robot.known_start_positions, expected)

    def test_fixed_seed_surrounds_target(self):
        robots, engine, grid, target = run_case_c(seed=17)
        required = set(target.get_surrounding_positions(grid))
        actual = set(robot.get_position() for robot in robots)
        self.assertEqual(actual, required)
        for robot in robots:
            self.assertEqual(robot.status, "COMPLETED")
            self.assertEqual(robot.target_position, target.get_position())

    def test_initial_positions_are_unique_and_not_target(self):
        robots, engine, grid, target = run_case_c(seed=17)
        starts = []
        for robot in robots:
            starts.append(robot.known_start_positions[robot.robot_id])
        self.assertEqual(len(starts), len(set(starts)))
        self.assertNotIn(target.get_position(), starts)

    def test_fixed_seed_reproducible(self):
        robots1, engine1, grid1, target1 = run_case_c(seed=17)
        robots2, engine2, grid2, target2 = run_case_c(seed=17)
        start1 = [r.known_start_positions[r.robot_id] for r in robots1]
        start2 = [r.known_start_positions[r.robot_id] for r in robots2]
        self.assertEqual(start1, start2)
        self.assertAlmostEqual(engine1.current_time, engine2.current_time)


if __name__ == "__main__":
    unittest.main()
