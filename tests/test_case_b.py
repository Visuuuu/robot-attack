import unittest
from case_b import run_case_b
from simulation.grid import Grid
from simulation.target import Target
from simulation.sensor import TargetSensor
from simulation.case_b_robot import CaseBRobot


class TestCaseB(unittest.TestCase):

    def test_target_initially_unknown(self):
        robot = CaseBRobot("R1", 1, 1)
        self.assertIsNone(robot.target_position)

    def test_detection_only_when_adjacent(self):
        sensor = TargetSensor(Target(4, 4))
        near = CaseBRobot("R1", 3, 4)
        far = CaseBRobot("R2", 1, 1)
        diagonal = CaseBRobot("R3", 3, 3)
        self.assertEqual(sensor.scan(near), (4, 4))
        self.assertIsNone(sensor.scan(far))
        self.assertIsNone(sensor.scan(diagonal))

    def test_all_robots_learn_and_surround(self):
        robots, engine, grid, target = run_case_b()
        required = set(target.get_surrounding_positions(grid))
        actual = set(robot.get_position() for robot in robots)
        self.assertEqual(required, actual)
        for robot in robots:
            self.assertEqual(robot.target_position, (4, 4))
            self.assertEqual(robot.status, "COMPLETED")

    def test_discovery_message_sent(self):
        robots, engine, grid, target = run_case_b()
        discovery_events = 0
        for robot in robots:
            discovery_events += robot.discovery_count
        self.assertGreaterEqual(discovery_events, 1)
        self.assertEqual(len(engine.moving_robots), 0)


if __name__ == "__main__":
    unittest.main()
