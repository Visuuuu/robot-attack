"""Targeted evidence for authentic sender IDs, non-conflicting grants, scale bounds."""
import contextlib
import io
import unittest

from case_d_hardened import run_hardened_case_d
from simulation.authenticated_messaging import AuthenticatedMessaging
from simulation.case_d_hardened import HardenedCaseDDefender
from simulation.engine import SimulationEngine
from simulation.grid import Grid
from simulation.robot import Robot
from simulation.sensor import TargetSensor
from simulation.target import Target


class FinalCaseDTests(unittest.TestCase):
    def setUp(self):
        self.engine = SimulationEngine()
        grid = Grid(7, 7)
        self.engine.set_environment(grid, Target(4, 4))
        self.net = AuthenticatedMessaging(self.engine)
        self.engine.set_messaging(self.net)
        self.voter = HardenedCaseDDefender('R1', 1, 1)
        self.engine.register_robot(self.voter)
        self.net.register_robot(self.voter)
        self.peers = []
        for name, pos in [('R2', (1, 2)), ('R3', (1, 3)),
                          ('R4', (1, 4)), ('R5', (1, 5))]:
            r = Robot(name, *pos)
            self.peers.append(r)
            self.engine.register_robot(r)
            self.net.register_robot(r)
        self.voter.configure_defense(self.engine, self.net,
                                    [r.robot_id for r in self.peers],
                                    grid, TargetSensor(Target(4, 4)))

    def send(self, robot, kind, **fields):
        self.net.send_message(robot, 'R1', kind, {'clock': 1, **fields})
        # Delivers only messages scheduled at the first network tick.
        self.engine.run()

    def test_competing_requests_never_receive_simultaneous_grants(self):
        self.send(self.peers[0], 'CELL_REQUEST', cell=(3, 3), stamp=1, number=1)
        self.assertEqual(self.voter.grant_locks[(3, 3)], ('R2', 1))
        self.send(self.peers[1], 'CELL_REQUEST', cell=(3, 3), stamp=2, number=7)
        self.assertEqual(self.voter.grant_locks[(3, 3)], ('R2', 1))
        self.assertEqual(self.voter.conflicting_grants_deferred, 1)
        self.send(self.peers[0], 'CELL_CANCEL', number=1)
        self.assertEqual(self.voter.grant_locks[(3, 3)], ('R3', 7))

    def test_duplicate_request_does_not_multiply_grants(self):
        self.send(self.peers[0], 'CELL_REQUEST', cell=(3, 3), stamp=1, number=1)
        self.send(self.peers[0], 'CELL_REQUEST', cell=(3, 3), stamp=1, number=1)
        self.assertEqual(self.voter.grant_locks[(3, 3)], ('R2', 1))

    def test_wrong_sender_cannot_cancel_another_robots_lock(self):
        self.send(self.peers[0], 'CELL_REQUEST', cell=(3, 3), stamp=1, number=1)
        self.send(self.peers[3], 'CELL_CANCEL', number=1)
        self.assertEqual(self.voter.grant_locks[(3, 3)], ('R2', 1))

    def test_many_seeds_and_multiple_grids(self):
        for size in [(7, 7), (9, 9), (8, 10), (11, 7)]:
            for seed in range(8):
                with self.subTest(size=size, seed=seed):
                    with contextlib.redirect_stdout(io.StringIO()):
                        defenders, _, _, result = run_hardened_case_d(
                            seed=seed, length=size[0], breadth=size[1])
                    self.assertTrue(result['surrounded'])
                    self.assertTrue(result['agreed'])
                    self.assertEqual(result['move_denials'], 0)
                    self.assertEqual(result['stalled_robots'], 0)
                    self.assertTrue(all(robot.status == 'GUARDING' for robot in defenders))

    def test_reject_infeasible_restricted_layout(self):
        with self.assertRaises(ValueError):
            run_hardened_case_d(length=4, breadth=7)


if __name__ == '__main__':
    unittest.main()
