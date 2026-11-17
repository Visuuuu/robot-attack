import unittest
from case_a_reservations import run_case_a
from simulation.grid import Grid
from simulation.target import Target
from simulation.engine import SimulationEngine
from simulation.messaging import Messaging
from simulation.reservation_robot import ReservationRobot


class TestReservations(unittest.TestCase):

    def test_four_robots_finish(self):
        robots, engine, target, grid = run_case_a()

        self.assertEqual(
            [r.status for r in robots],
            ["COMPLETED"] * 4
        )

        total_moves = sum(
            r.moves_completed for r in robots
        )

        self.assertEqual(total_moves, 20)

        final_positions = set(
            r.get_position() for r in robots
        )

        required = set(
            target.get_surrounding_positions(grid)
        )

        self.assertEqual(final_positions, required)

        self.assertAlmostEqual(
            engine.current_time, 5.11
        )

        self.assertEqual(
            sum(r.messages_sent for r in robots),
            180
        )

    def test_same_cell_conflict(self):

        engine = SimulationEngine()
        engine.set_environment(
            Grid(5, 5),
            Target(4, 4)
        )

        network = Messaging(engine, 0.01)
        engine.set_messaging(network)

        r1 = ReservationRobot("R1", 1, 2)
        r2 = ReservationRobot("R2", 2, 1)

        for robot in [r1, r2]:

            network.register_robot(robot)
            engine.register_robot(robot)

            robot.assigned_position = (2, 2)

            if robot.robot_id == "R1":
                peers = ["R2"]
            else:
                peers = ["R1"]

            robot.configure(engine, network, peers)

        r1.start()
        r2.start()

        engine.run()

        self.assertEqual(r1.get_position(), (2, 2))
        self.assertEqual(r2.get_position(), (2, 1))

        self.assertEqual(r2.status, "REQUESTING")

        self.assertEqual(
            len(engine.moving_robots), 0
        )

    def test_independent_clocks(self):

        robots, engine, target, grid = run_case_a()

        for robot in robots:
            self.assertGreater(robot.clock, 0)


if __name__ == "__main__":
    unittest.main()
