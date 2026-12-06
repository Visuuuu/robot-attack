import unittest

from scenarios.case_d import run_case_d
from simulation.byzantine_legacy import CaseDDefender, ByzantineRobot
from simulation.engine import SimulationEngine
from simulation.world import Grid
from simulation.world import Target


class TestCaseD(unittest.TestCase):

    def test_benign_quorum_agrees_despite_false_claims(self):
        defenders, malicious, engine, outcome = run_case_d()
        self.assertTrue(outcome["agreed"])
        for defender in defenders:
            self.assertEqual(defender.target_position, (4, 4))
            self.assertEqual(defender.status, "GUARDING")

    def test_all_four_guard_cells_occupied(self):
        defenders, malicious, engine, outcome = run_case_d()
        self.assertTrue(outcome["surrounded"])
        self.assertEqual(outcome["defender_moves"], 4)

    def test_malicious_intrusion_blocked_after_guarding(self):
        defenders, malicious, engine, outcome = run_case_d()
        self.assertTrue(outcome["intrusion_blocked"])
        self.assertFalse(outcome["attacker_reached_neighbor"])
        self.assertEqual(malicious.get_position(), (3, 3))

    def test_false_claim_has_no_quorum(self):
        robot = CaseDDefender("R1", 2, 4)
        robot.record_claim("R5", (1, 7))
        self.assertIsNone(robot.accepted_target)
        robot.record_claim("R2", (4, 4))
        robot.record_claim("R3", (4, 4))
        self.assertIsNone(robot.accepted_target)
        robot.record_claim("R4", (4, 4))
        self.assertEqual(robot.accepted_target, (4, 4))

    def test_conflicting_claim_from_same_sender_not_double_counted(self):
        robot = CaseDDefender("R1", 2, 4)
        robot.record_claim("R5", (1, 7))
        robot.record_claim("R5", (7, 1))
        self.assertEqual(robot.equivocations, 1)
        self.assertEqual(len(robot.claims), 1)

    def test_early_intruder_can_reach_unprotected_neighbor(self):
        # Negative test: no physical defense exists before guards arrive.
        engine = SimulationEngine()
        engine.set_environment(Grid(7, 7), Target(4, 4))
        intruder = ByzantineRobot("R5", 1, 1)
        engine.register_robot(intruder)
        for row, col in [(2, 1), (3, 1), (3, 2), (3, 3), (3, 4)]:
            engine.request_move(intruder, row, col)
            engine.run()
        self.assertEqual(intruder.get_position(), (3, 4))

    def test_multiple_randomized_assignments_of_start_cells(self):
        for seed in range(8):
            defenders, malicious, engine, outcome = run_case_d(seed=seed)
            self.assertTrue(outcome["surrounded"])
            self.assertTrue(outcome["agreed"])
            self.assertFalse(outcome["attacker_reached_neighbor"])


if __name__ == "__main__":
    unittest.main()
