import contextlib
import io
import unittest
from scenarios.abc import run_case_c
from simulation.search import CaseCRobot


class TestCaseCDeadlockRecovery(unittest.TestCase):

    def run_seed(self, seed):
        with contextlib.redirect_stdout(io.StringIO()):
            return run_case_c(seed=seed)

    def test_twenty_seeds_surround_target(self):
        for seed in range(20):
            robots, engine, grid, target = self.run_seed(seed)
            required = set(target.get_surrounding_positions(grid))
            actual = {robot.get_position() for robot in robots}
            self.assertEqual(actual, required, 'seed: ' + str(seed))
            self.assertTrue(all(r.status == 'COMPLETED' for r in robots))

    def test_fifty_seeds_no_collisions_or_invalid_moves(self):
        for seed in range(50):
            robots, engine, grid, target = self.run_seed(seed)
            positions = [r.get_position() for r in robots]
            self.assertEqual(len(positions), len(set(positions)))
            self.assertNotIn(target.get_position(), positions)
            self.assertEqual(engine.moving_robots, [])

    def test_known_positions_are_learned_by_messages(self):
        robots, engine, grid, target = self.run_seed(5)
        actual_starts = {}
        for robot in robots:
            actual_starts[robot.robot_id] = robot.known_start_positions[robot.robot_id]
        for robot in robots:
            self.assertEqual(robot.known_start_positions, actual_starts)
            self.assertTrue(robot.roster_ready)

    def test_stale_grant_does_not_restart_cancelled_request(self):
        robot = CaseCRobot('R1', 1, 1)
        robot.roster_ready = True
        robot.request_number = 2
        robot.request = None
        robot.status = 'WAITING'
        robot.peers = ['R2']
        robot.receive_message({
            'sender': 'R2',
            'receiver': 'R1',
            'type': 'CELL_GRANT',
            'content': {'clock': 7, 'number': 1}
        })
        self.assertIsNone(robot.request)
        self.assertEqual(robot.status, 'WAITING')

    def test_previous_oscillation_seed_finishes(self):
        robots, engine, grid, target = self.run_seed(308)
        self.assertEqual(
            set(target.get_surrounding_positions(grid)),
            {r.get_position() for r in robots}
        )
        for robot in robots:
            self.assertLess(robot.moves_completed, 12 * grid.length * grid.breadth)

    def test_previous_cycle_seed_completes(self):
        robots, engine, grid, target = self.run_seed(5)
        self.assertTrue(all(r.status == 'COMPLETED' for r in robots))
        self.assertEqual(len(engine.events), 0)


if __name__ == '__main__':
    unittest.main()
