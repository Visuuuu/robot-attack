"""Offline diagnostics only: does not influence robot decisions."""
import contextlib
import io
from scenarios.abc import run_case_c


def find_wait_cycles(robots):
    # Every robot can wait for another robot's cell permission.
    # A cycle in this graph indicates one possible deadlock cause.
    waits = {}
    for robot in robots:
        if robot.status == 'REQUESTING' and robot.waiting_for:
            waits[robot.robot_id] = robot.waiting_for.copy()

    cycles = []
    for start in waits:
        stack = [(start, [start])]
        while stack:
            current, path = stack.pop()
            for other in waits.get(current, []):
                if other == start and len(path) > 1:
                    cycle = sorted(path)
                    if cycle not in cycles:
                        cycles.append(cycle)
                elif other not in path:
                    stack.append((other, path + [other]))
    return cycles


def inspect(seed=5):
    with contextlib.redirect_stdout(io.StringIO()):
        robots, engine, grid, target = run_case_c(seed=seed)
    cycles = find_wait_cycles(robots)
    final = {robot.get_position() for robot in robots}
    surrounded = set(target.get_surrounding_positions(grid)).issubset(final)
    return robots, cycles, surrounded


if __name__ == '__main__':
    for seed in [5, 7, 17]:
        robots, cycles, surrounded = inspect(seed)
        print('Seed:', seed, 'Surrounded:', surrounded)
        print('Waiting cycles:', cycles)
        for robot in robots:
            if robot.status == 'REQUESTING':
                print(robot.robot_id, 'waits for', robot.waiting_for,
                      'requested cell:', robot.request['cell'])
        print()
