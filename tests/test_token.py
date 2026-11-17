
import unittest

from simulation.robot import Robot
from simulation.engine import SimulationEngine
from simulation.messaging import Messaging


class TestToken(unittest.TestCase):

    def setUp(self):

        self.engine = SimulationEngine()
        self.messaging = Messaging(self.engine, 0.01)

        self.engine.set_messaging(self.messaging)

        self.robot1 = Robot("R1", 1, 1)
        self.robot2 = Robot("R2", 1, 7)

        self.messaging.register_robot(self.robot1)
        self.messaging.register_robot(self.robot2)

        self.robot1.set_messaging(self.messaging)
        self.robot2.set_messaging(self.messaging)

        self.robot1.has_token = True

    def test_initial_token_owner(self):

        self.assertTrue(self.robot1.has_token)
        self.assertFalse(self.robot2.has_token)

    def test_token_passing(self):

        self.robot1.pass_token("R2")

        self.engine.run()

        self.assertFalse(self.robot1.has_token)
        self.assertTrue(self.robot2.has_token)

    def test_token_delivery_delay(self):

        self.robot1.pass_token("R2")

        # Token is still traveling
        self.assertFalse(self.robot1.has_token)
        self.assertFalse(self.robot2.has_token)

        self.engine.run()

        self.assertTrue(self.robot2.has_token)

    def test_robot_without_token(self):

        result = self.robot2.pass_token("R1")

        self.assertFalse(result)
        self.assertEqual(len(self.engine.events), 0)

    def test_token_return(self):

        self.robot1.pass_token("R2")
        self.engine.run()

        self.robot2.pass_token("R1")
        self.engine.run()

        self.assertTrue(self.robot1.has_token)
        self.assertFalse(self.robot2.has_token)

    def test_no_self_transfer(self):

        with self.assertRaises(ValueError):
            self.robot1.pass_token("R1")


if __name__ == "__main__":
    unittest.main()
