import unittest
from simulation.robot import Robot


class TestRobot(unittest.TestCase):

    def test_robot_creation(self):
        robot = Robot("R1", 1, 1)

        self.assertEqual(robot.robot_id, "R1")
        self.assertEqual(robot.get_position(), (1, 1))
        self.assertEqual(robot.status, "WAITING")

    def test_target_position(self):
        robot = Robot("R1", 1, 1)

        robot.set_target_position(4, 4)

        self.assertEqual(robot.target_position, (4, 4))

    def test_assigned_position(self):
        robot = Robot("R2", 1, 7)

        robot.set_assigned_position(4, 5)

        self.assertEqual(robot.assigned_position, (4, 5))

    def test_status_change(self):
        robot = Robot("R3", 7, 1)

        robot.set_status("MOVING")

        self.assertEqual(robot.status, "MOVING")

    def test_independent_robot_state(self):
        robot1 = Robot("R1", 1, 1)
        robot2 = Robot("R2", 1, 7)

        robot1.set_status("MOVING")

        self.assertEqual(robot1.status, "MOVING")
        self.assertEqual(robot2.status, "WAITING")


if __name__ == "__main__":
    unittest.main()
