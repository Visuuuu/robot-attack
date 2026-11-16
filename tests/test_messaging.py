import unittest
from simulation.robot import Robot
from simulation.engine import SimulationEngine
from simulation.messaging import Messaging


class TestMessaging(unittest.TestCase):

    def setUp(self):
        self.engine = SimulationEngine()
        self.messaging = Messaging(self.engine, 0.01)

        self.engine.set_messaging(self.messaging)

        self.robot1 = Robot("R1", 1, 1)
        self.robot2 = Robot("R2", 1, 7)

        self.messaging.register_robot(self.robot1)
        self.messaging.register_robot(self.robot2)

    def test_message_is_scheduled(self):

        self.messaging.send_message(
            "R1", "R2", "HELLO", "Hi"
        )

        self.assertEqual(len(self.engine.events), 1)
        self.assertEqual(len(self.robot2.inbox), 0)

    def test_message_delivery(self):

        self.messaging.send_message(
            "R1", "R2", "HELLO", "Hi"
        )

        self.engine.run()

        self.assertEqual(len(self.robot2.inbox), 1)

        message = self.robot2.inbox[0]

        self.assertEqual(message["sender"], "R1")
        self.assertEqual(message["type"], "HELLO")

    def test_receiver_only(self):

        self.messaging.send_message(
            "R1", "R2", "HELLO", "Hi"
        )

        self.engine.run()

        self.assertEqual(len(self.robot1.inbox), 0)
        self.assertEqual(len(self.robot2.inbox), 1)

    def test_message_delay(self):

        self.messaging.send_message(
            "R1", "R2", "HELLO", "Hi"
        )

        self.engine.run()

        self.assertAlmostEqual(
            self.engine.current_time, 0.01
        )

    def test_unknown_receiver(self):

        with self.assertRaises(ValueError):
            self.messaging.send_message(
                "R1", "R9", "HELLO", "Hi"
            )

    def test_duplicate_robot_id(self):

        another_robot = Robot("R1", 4, 4)

        with self.assertRaises(ValueError):
            self.messaging.register_robot(another_robot)

    def test_invalid_message_delay(self):

        with self.assertRaises(ValueError):
            Messaging(self.engine, -1)


if __name__ == "__main__":
    unittest.main()
