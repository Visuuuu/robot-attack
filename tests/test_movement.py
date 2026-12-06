import unittest
from simulation.world import Grid
from simulation.world import Target
from simulation.robot import Robot
from simulation.engine import SimulationEngine
from simulation.messaging import Messaging


class TestMovement(unittest.TestCase):

    def setUp(self):

        self.grid = Grid(7, 7)
        self.target = Target(4, 4)

        self.engine = SimulationEngine()
        self.messaging = Messaging(self.engine, 0.01)

        self.engine.set_environment(self.grid, self.target)
        self.engine.set_messaging(self.messaging)

        self.robot1 = Robot("R1", 1, 1)
        self.robot2 = Robot("R2", 1, 7)

        for robot in [self.robot1, self.robot2]:
            self.engine.register_robot(robot)
            self.messaging.register_robot(robot)
            robot.set_messaging(self.messaging)

        self.robot1.has_token = True
        self.robot1.set_assigned_position(3, 4)

    def test_robot_moves_one_cell(self):

        self.robot1.start_move(self.engine, "R2")
        self.engine.run()

        self.assertEqual(
            self.robot1.get_position(), (2, 1)
        )

    def test_movement_takes_one_time_unit(self):

        self.robot1.start_move(self.engine, "R2")

        self.assertEqual(
            self.robot1.get_position(), (1, 1)
        )

        self.engine.process_next_event()

        # Processing an event without its handler
        # does not complete the physical movement.
        self.assertEqual(
            self.robot1.get_position(), (1, 1)
        )

    def test_token_passed_after_movement(self):

        self.robot1.start_move(self.engine, "R2")

        self.assertTrue(self.robot1.has_token)

        self.engine.run()

        self.assertFalse(self.robot1.has_token)
        self.assertTrue(self.robot2.has_token)

    def test_robot_without_token_cannot_move(self):

        self.robot1.has_token = False

        result = self.robot1.start_move(
            self.engine, "R2"
        )

        self.assertFalse(result)
        self.assertEqual(len(self.engine.events), 0)

    def test_occupied_cell_rejected(self):

        robot3 = Robot("R3", 2, 1)
        self.engine.register_robot(robot3)

        with self.assertRaises(ValueError):
            self.robot1.start_move(self.engine, "R2")

    def test_non_neighbor_move_rejected(self):

        with self.assertRaises(ValueError):
            self.engine.request_move(
                self.robot1, 5, 5
            )

    def test_target_cell_rejected(self):

        robot3 = Robot("R3", 3, 4)
        self.engine.register_robot(robot3)

        with self.assertRaises(ValueError):
            self.engine.request_move(
                robot3, 4, 4
            )


if __name__ == "__main__":
    unittest.main()
