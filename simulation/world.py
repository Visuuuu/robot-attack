"""Consolidated simulation.world implementation; protocol definitions retained from the course release."""


# ---- grid ----
class Grid:

    def __init__(self, length, breadth):
        if length < 1 or breadth < 1:
            raise ValueError("Grid dimensions must be positive")

        self.length = length
        self.breadth = breadth

    def is_valid_position(self, row, col):

        if row < 1 or row > self.length:
            return False

        if col < 1 or col > self.breadth:
            return False

        return True

    def get_neighbors(self, row, col):

        if not self.is_valid_position(row, col):
            raise ValueError("Position is outside the grid")

        neighbors = []

        # North
        if self.is_valid_position(row - 1, col):
            neighbors.append((row - 1, col))

        # South
        if self.is_valid_position(row + 1, col):
            neighbors.append((row + 1, col))

        # West
        if self.is_valid_position(row, col - 1):
            neighbors.append((row, col - 1))

        # East
        if self.is_valid_position(row, col + 1):
            neighbors.append((row, col + 1))

        return neighbors


# ---- target ----
class Target:

    def __init__(self, row, col):
        self.row = row
        self.col = col

    def get_position(self):
        return (self.row, self.col)

    def get_surrounding_positions(self, grid):

        positions = grid.get_neighbors(self.row, self.col)

        return positions


# ---- sensor ----
class TargetSensor:
    def __init__(self, target):
        self.target = target

    def scan(self, robot):
        row, col = robot.get_position()
        target_row, target_col = self.target.get_position()
        distance = abs(row - target_row) + abs(col - target_col)

        if distance == 1:
            return (target_row, target_col)

        return None


# ---- assignment ----
from itertools import permutations


def get_distance(start, end):
    row1, col1 = start
    row2, col2 = end

    distance = abs(row1 - row2) + abs(col1 - col2)

    return distance


def calculate_assignment(known_positions, target_position, grid):

    target_row, target_col = target_position

    surrounding_cells = grid.get_neighbors(
        target_row, target_col
    )

    robot_ids = sorted(known_positions.keys())

    if len(robot_ids) < len(surrounding_cells):
        raise ValueError("Not enough robots to surround target")

    best_assignment = {}
    best_distance = None

    for selected_robots in permutations(
        robot_ids, len(surrounding_cells)
    ):

        total_distance = 0
        assignment = {}

        for i in range(len(surrounding_cells)):
            robot_id = selected_robots[i]
            destination = surrounding_cells[i]

            start = known_positions[robot_id]

            total_distance += get_distance(
                start, destination
            )

            assignment[robot_id] = destination

        if best_distance is None or total_distance < best_distance:
            best_distance = total_distance
            best_assignment = assignment

    return best_assignment
