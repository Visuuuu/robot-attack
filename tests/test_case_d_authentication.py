import unittest

from simulation.authenticated_messaging import AuthenticatedMessaging
from simulation.engine import SimulationEngine
from simulation.robot import Robot
from case_d_hardened import run_hardened_case_d


class TestCaseDAuthentication(unittest.TestCase):
    def setUp(self):
        self.engine = SimulationEngine()
        self.network = AuthenticatedMessaging(self.engine)
        self.engine.set_messaging(self.network)
        self.r1 = Robot("R1", 1, 1)
        self.r2 = Robot("R2", 1, 2)
        self.r5 = Robot("R5", 2, 2)
        for robot in (self.r1, self.r2, self.r5):
            self.network.register_robot(robot)

    def test_claimed_identity_is_rejected(self):
        with self.assertRaises(PermissionError):
            self.network.send_message("R2", "R1", "TARGET_CLAIM", {"position": (4, 4)})
        self.assertEqual(len(self.engine.events), 0)

    def test_clone_with_stolen_id_is_rejected(self):
        impersonator = Robot("R2", 1, 3)
        with self.assertRaises(PermissionError):
            self.network.send_message(impersonator, "R1", "TARGET_CLAIM", {"position": (4, 4)})

    def test_genuine_malicious_sender_cannot_change_identity(self):
        self.network.send_message(self.r5, "R1", "TARGET_CLAIM", {"sender": "R2", "position": (4, 4)})
        self.engine.run()
        self.assertEqual(self.r1.inbox[0]["sender"], "R5")
        self.assertEqual(self.r1.inbox[0]["content"]["sender"], "R2")

    def test_registered_honest_robot_sends(self):
        self.network.send_message(self.r2, "R1", "HELLO", {"clock": 1})
        self.engine.run()
        self.assertEqual(self.r1.inbox[0]["sender"], "R2")

    def test_restricted_case_still_completes(self):
        _, _, _, result = run_hardened_case_d()
        self.assertTrue(result["surrounded"])
        self.assertTrue(result["agreed"])


if __name__ == "__main__":
    unittest.main()
