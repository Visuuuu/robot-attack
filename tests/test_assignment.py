import unittest
from simulation.grid import Grid
from simulation.robot import Robot
from simulation.assignment import calculate_assignment
from simulation.assignment import get_distance


class TestAssignment(unittest.TestCase):

    def setUp(self):
        self.grid = Grid(7, 7)

        self.positions = {
            "R1": (1, 1),
            "R2": (1, 7),
            "R3": (7, 1),
            "R4": (7, 7)
        }

    def test_manhattan_distance(self):
        distance = get_distance((1, 1), (3, 4))
        self.assertEqual(distance, 5)

    def test_four_robots_assigned(self):
        assignment = calculate_assignment(
            self.positions, (4, 4), self.grid
        )

        self.assertEqual(len(assignment), 4)

    def test_unique_destinations(self):
        assignment = calculate_assignment(
            self.positions, (4, 4), self.grid
        )

        destinations = list(assignment.values())

        self.assertEqual(
            len(destinations),
            len(set(destinations))
        )

    def test_minimum_distance(self):
        assignment = calculate_assignment(
            self.positions, (4, 4), self.grid
        )

        total = 0

        for robot_id in assignment:
            start = self.positions[robot_id]
            destination = assignment[robot_id]

            total += get_distance(start, destination)

        self.assertEqual(total, 20)

    def test_independent_agreement(self):
        robot1 = Robot("R1", 1, 1)
        robot2 = Robot("R2", 1, 7)

        for robot in [robot1, robot2]:
            robot.set_target_position(4, 4)
            robot.set_known_start_positions(self.positions)
            robot.calculate_my_assignment(self.grid)

        self.assertEqual(
            robot1.assignment_map,
            robot2.assignment_map
        )

    def test_corner_target(self):
        assignment = calculate_assignment(
            self.positions, (1, 1), self.grid
        )

        self.assertEqual(len(assignment), 2)

    def test_not_enough_robots(self):
        positions = {
            "R1": (1, 1),
            "R2": (1, 7)
        }

        with self.assertRaises(ValueError):
            calculate_assignment(
                positions, (4, 4), self.grid
            )

    def test_extra_robot(self):
        positions = self.positions.copy()
        positions["R5"] = (2, 4)

        assignment = calculate_assignment(
            positions, (4, 4), self.grid
        )

        self.assertEqual(len(assignment), 4)


if __name__ == "__main__":
    unittest.main()
