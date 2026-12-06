import unittest

from scenarios.case_d import run_hardened_case_d
from simulation.world import Grid
from simulation.world import Target
from simulation.world import TargetSensor
from simulation.engine import SimulationEngine
from simulation.messaging import Messaging
from simulation.byzantine_legacy import HardenedCaseDDefender
from simulation.byzantine_legacy import ByzantineRobot


class TestCaseDHardening(unittest.TestCase):

    def make_defender(self):
        engine = SimulationEngine()
        grid = Grid(7, 7)
        target = Target(4, 4)
        engine.set_environment(grid, target)
        network = Messaging(engine, 0.01)
        engine.set_messaging(network)
        robot = HardenedCaseDDefender("R1", 2, 4)
        engine.register_robot(robot)
        network.register_robot(robot)
        robot.configure_defense(engine, network, ["R2", "R3", "R4", "R5"], grid, TargetSensor(target))
        return robot

    def test_false_claim_is_not_accepted(self):
        robot = self.make_defender()
        robot.receive_message({"sender": "R5", "type": "TARGET_CLAIM", "content": {"position": (1, 7), "clock": 1}})
        self.assertIsNone(robot.accepted_target)

    def test_claims_need_three_distinct_senders(self):
        robot = self.make_defender()
        for i in range(3):
            robot.receive_message({"sender": "R5", "type": "TARGET_CLAIM", "content": {"position": (1, 7), "clock": i + 1}})
        self.assertIsNone(robot.accepted_target)
        self.assertEqual(len(robot.claims), 1)

    def test_equivocation_detected(self):
        robot = self.make_defender()
        for position in [(1, 7), (7, 1)]:
            robot.receive_message({"sender": "R5", "type": "TARGET_CLAIM", "content": {"position": position, "clock": 1}})
        self.assertEqual(robot.equivocations, 1)

    def test_unknown_sender_rejected(self):
        robot = self.make_defender()
        robot.receive_message({"sender": "R99", "type": "TARGET_CLAIM", "content": {"position": (4, 4), "clock": 1}})
        self.assertEqual(robot.rejected_messages, 1)
        self.assertEqual(robot.claims, {})

    def test_malformed_claim_rejected(self):
        robot = self.make_defender()
        robot.receive_message({"sender": "R5", "type": "TARGET_CLAIM", "content": {"position": (99, 99), "clock": 1}})
        robot.receive_message({"sender": "R5", "type": "TARGET_CLAIM", "content": {"position": "invalid", "clock": 2}})
        self.assertEqual(robot.rejected_messages, 2)

    def test_malformed_grant_rejected(self):
        robot = self.make_defender()
        robot.receive_message({"sender": "R5", "type": "CELL_GRANT", "content": {"number": "bad", "clock": 1}})
        self.assertEqual(robot.rejected_messages, 1)

    def test_full_scenario(self):
        honest, attacker, engine, outcome = run_hardened_case_d()
        self.assertTrue(outcome["surrounded"])
        self.assertTrue(outcome["agreed"])
        self.assertGreaterEqual(outcome["invalid_messages_rejected"], 4)

    def test_multiple_start_arrangements(self):
        for seed in range(30):
            honest, attacker, engine, outcome = run_hardened_case_d(seed)
            self.assertTrue(outcome["surrounded"])
            self.assertTrue(outcome["agreed"])

    def test_three_honest_robots_cannot_surround_interior_target(self):
        grid = Grid(7, 7)
        target = Target(4, 4)
        required = len(target.get_surrounding_positions(grid))
        honest_robots = 4 - 1
        self.assertLess(honest_robots, required)

    def test_early_intrusion_still_possible(self):
        engine = SimulationEngine()
        engine.set_environment(Grid(7, 7), Target(4, 4))
        attacker = ByzantineRobot("R5", 1, 1)
        engine.register_robot(attacker)
        for cell in [(2, 1), (3, 1), (3, 2), (3, 3), (3, 4)]:
            engine.request_move(attacker, cell[0], cell[1])
            engine.run()
        self.assertEqual(attacker.get_position(), (3, 4))


if __name__ == "__main__":
    unittest.main()
