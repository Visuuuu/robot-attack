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
