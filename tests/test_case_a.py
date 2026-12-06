import unittest
from simulation.world import Grid
from simulation.world import Target
from simulation.robot import Robot
from simulation.engine import SimulationEngine
from simulation.messaging import Messaging


class TestCaseA(unittest.TestCase):

    def setUp(self):

        self.grid = Grid(7, 7)
        self.target = Target(4, 4)

        self.robots = [
            Robot("R1", 1, 1),
            Robot("R2", 1, 7),
            Robot("R3", 7, 1),
            Robot("R4", 7, 7)
        ]

        positions = {
            "R1": (1, 1),
            "R2": (1, 7),
            "R3": (7, 1),
            "R4": (7, 7)
        }

        self.engine = SimulationEngine()
        self.messaging = Messaging(self.engine, 0.01)

        self.engine.set_environment(
            self.grid, self.target
        )

        self.engine.set_messaging(self.messaging)

        for i in range(len(self.robots)):

            robot = self.robots[i]

            self.engine.register_robot(robot)
            self.messaging.register_robot(robot)

            robot.set_messaging(self.messaging)
            robot.set_target_position(4, 4)
            robot.set_known_start_positions(positions)

            robot.calculate_my_assignment(self.grid)

            next_index = (i + 1) % len(self.robots)
            next_id = self.robots[next_index].robot_id

            robot.enable_auto_movement(
                self.engine,
                next_id,
                len(self.robots)
            )

        self.robots[0].has_token = True

    def run_case_a(self):
        self.robots[0].take_turn()
        self.engine.run()

    def test_all_robots_complete(self):

        self.run_case_a()

        for robot in self.robots:
            self.assertEqual(robot.status, "COMPLETED")

    def test_target_is_surrounded(self):

        self.run_case_a()

        required = self.target.get_surrounding_positions(
            self.grid
        )

        final_positions = []

        for robot in self.robots:
            final_positions.append(robot.get_position())

        for position in required:
            self.assertIn(position, final_positions)

    def test_final_positions_are_unique(self):

        self.run_case_a()

        positions = []

        for robot in self.robots:
            positions.append(robot.get_position())

        self.assertEqual(len(positions), len(set(positions)))

    def test_total_movements(self):

        self.run_case_a()

        total = 0

        for robot in self.robots:
            total += robot.moves_completed

        self.assertEqual(total, 20)

    def test_completion_time(self):

        self.run_case_a()

        self.assertAlmostEqual(
            self.engine.current_time,
            20.19,
            places=5
        )

    def test_no_movement_remaining(self):

        self.run_case_a()

        self.assertEqual(len(self.engine.events), 0)
        self.assertEqual(len(self.engine.moving_robots), 0)


if __name__ == "__main__":
    unittest.main()
