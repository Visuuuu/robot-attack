"""Consolidated simulation.search implementation; protocol definitions retained from the course release."""


# ---- case_b_robot ----
from simulation.robot import ReservationRobot


class CaseBRobot(ReservationRobot):

    def __init__(self, robot_id, row, col):
        super().__init__(robot_id, row, col)
        self.sensor = None
        self.grid = None
        self.search_path = []
        self.search_index = 0
        self.mode = "SEARCH"
        self.discovery_count = 0

    def configure_search(self, sensor, grid, search_path):
        self.sensor = sensor
        self.grid = grid
        self.search_path = search_path.copy()

    def learn_target(self, target_position):
        if self.target_position is not None:
            if self.target_position != target_position:
                raise ValueError("Conflicting target information")
            return

        self.set_target_position(target_position[0], target_position[1])
        self.calculate_my_assignment(self.grid)
        self.mode = "SURROUND"

    def choose_next_position(self):
        if self.mode == "SURROUND":
            return super().choose_next_position()

        detected = self.sensor.scan(self)

        if detected is not None:
            self.discovery_count += 1
            self.learn_target(detected)
            self.broadcast("TARGET_FOUND", {"position": detected})
            return super().choose_next_position()

        while self.search_index < len(self.search_path):
            waypoint = self.search_path[self.search_index]

            if waypoint == self.get_position():
                self.search_index += 1
                continue

            row, col = waypoint

            if self.row < row:
                return (self.row + 1, self.col)
            if self.row > row:
                return (self.row - 1, self.col)
            if self.col < col:
                return (self.row, self.col + 1)
            if self.col > col:
                return (self.row, self.col - 1)

        return None

    def start(self):
        self.status = "SEARCHING"
        self.request_next_cell()

    def receive_message(self, message):
        if message["type"] == "TARGET_FOUND":
            self.inbox.append(message)
            content = message["content"]
            self.clock = max(self.clock, content["clock"]) + 1
            self.learn_target(content["position"])

            if self.request is None and self.status != "MOVING":
                self.request_next_cell()
            return

        super().receive_message(message)


# ---- case_c_robot ----
from collections import deque


class CaseCRobot(CaseBRobot):
    """Case C: robot decisions use messages and their own local knowledge only."""

    def __init__(self, robot_id, row, col):
        super().__init__(robot_id, row, col)
        self.known_start_positions = {robot_id: (row, col)}
        self.peer_positions = {}
        self.peer_requests = {}
        self.roster_ready = False
        self.roster_conflicts = 0
        self.retry_generation = 0
        self.retries_without_move = 0
        self.max_retries = 35
        self.blocked_cells = set()
        self.last_requested_cell = None
        self.search_steps_for_waypoint = 0
        self.total_move_limit = None

    def start(self):
        self.broadcast('START_POSITION', {'position': self.get_position()})
        self.status = 'WAITING_FOR_ROSTER'
        # Wait to learn occupied starting positions before moving.

    def activate_exploration(self):
        if self.roster_ready and self.target_position is None:
            self.mode = 'SEARCH'
            self.status = 'SEARCHING'
            self.request_next_cell()

    def learn_target(self, target_position):
        if self.target_position is not None:
            if self.target_position != target_position:
                raise ValueError('Conflicting target discoveries')
            return
        self.set_target_position(*target_position)
        if self.roster_ready:
            self.activate_assignment()
        else:
            self.mode = 'WAITING_FOR_ROSTER'

    def activate_assignment(self):
        self.calculate_my_assignment(self.grid)
        self.mode = 'SURROUND'
        if self.status != 'MOVING':
            self.status = 'WAITING'

    def blocked_for_routing(self):
        blocked = set(self.peer_positions.values())
        for other, item in self.peer_requests.items():
            if other != self.robot_id:
                blocked.add(item)
        if self.target_position is not None:
            blocked.add(self.target_position)
        blocked.update(self.blocked_cells)
        blocked.discard(self.get_position())
        return blocked

    def shortest_step(self, goal, blocked):
        start = self.get_position()
        if goal is None or goal == start or goal in blocked:
            return None
        queue = deque([start])
        previous = {start: None}
        while queue:
            current = queue.popleft()
            if current == goal:
                break
            for next_cell in self.grid.get_neighbors(*current):
                if next_cell not in previous and next_cell not in blocked:
                    previous[next_cell] = current
                    queue.append(next_cell)
        if goal not in previous:
            return None
        cell = goal
        while previous[cell] != start:
            cell = previous[cell]
        return cell

    def choose_next_position(self):
        if not self.roster_ready:
            return None
        if self.mode == 'SEARCH':
            detected = self.sensor.scan(self)
            if detected is not None:
                self.discovery_count += 1
                self.learn_target(detected)
                self.broadcast('TARGET_FOUND', {'position': detected})

        blocked = self.blocked_for_routing()
        if self.mode == 'SURROUND':
            return self.shortest_step(self.assigned_position, blocked)
        if self.mode != 'SEARCH':
            return None

        while self.search_index < len(self.search_path):
            goal = self.search_path[self.search_index]
            if goal == self.get_position():
                self.search_index += 1
                self.search_steps_for_waypoint = 0
                continue
            if goal in blocked:
                # Can't reach an occupied waypoint now. Try later waypoints.
                self.search_index += 1
                self.search_steps_for_waypoint = 0
                continue
            step = self.shortest_step(goal, blocked)
            if step is not None:
                return step
            self.search_index += 1
            self.search_steps_for_waypoint = 0
        return None

    def schedule_retry(self):
        self.retry_generation += 1
        generation = self.retry_generation
        message = {
            'sender': self.robot_id,
            'receiver': self.robot_id,
            'type': 'RETRY',
            'content': {'clock': self.clock, 'generation': generation}
        }
        # The event scheduler implements local timeout delivery; robots do not
        # read or compare the simulator's global current_time.
        self.engine.schedule_event(0.35, 'MESSAGE_DELIVERY', message)

    def cancel_request(self):
        if self.request is None:
            return
        number = self.request['number']
        self.broadcast('CELL_CANCEL', {'number': number})
        self.request = None
        self.waiting_for = []
        self.status = 'WAITING'
        self.release_deferred()

    def request_next_cell(self):
        if not self.roster_ready or self.status == 'MOVING' or self.request is not None:
            return
        if self.total_move_limit is not None and self.moves_completed >= self.total_move_limit:
            self.status = 'STALLED'
            return
        if self.mode == 'SURROUND' and self.get_position() == self.assigned_position:
            self.status = 'COMPLETED'
            self.release_deferred()
            return
        if self.retries_without_move >= self.max_retries:
            self.status = 'STALLED'
            return

        cell = self.choose_next_position()
        if cell is None:
            if self.mode == 'SEARCH' and self.search_index >= len(self.search_path):
                self.status = 'SEARCH_DONE'
                return
            self.status = 'WAITING_FOR_PATH'
            self.schedule_retry()
            return

        self.clock += 1
        self.request_number += 1
        self.request = {'cell': cell, 'stamp': self.clock, 'number': self.request_number}
        self.last_requested_cell = cell
        self.waiting_for = self.peers.copy()
        self.status = 'REQUESTING'
        self.broadcast('CELL_REQUEST', self.request)
        self.schedule_retry()
        if not self.waiting_for:
            self.begin_move()

    def begin_move(self):
        if self.request is None or self.status != 'REQUESTING':
            return
        cell = self.request['cell']
        # The physical engine remains an independent safety backstop.
        # A denial is not treated as a completed move.
        try:
            self.engine.request_move(self, *cell)
        except ValueError:
            self.blocked_cells.add(cell)
            self.cancel_request()
            self.retries_without_move += 1
            self.request_next_cell()
            return
        self.status = 'MOVING'
        self.retry_generation += 1

    def receive_message(self, message):
        kind = message['type']
        sender = message['sender']
        content = message['content']
        self.inbox.append(message)
        self.clock = max(self.clock, content['clock']) + 1

        if kind == 'START_POSITION':
            position = tuple(content['position'])
            if sender not in self.peers:
                raise ValueError('Unknown peer')
            if sender in self.known_start_positions:
                if self.known_start_positions[sender] != position:
                    self.roster_conflicts += 1
                    raise ValueError('Conflicting initial positions')
            else:
                self.known_start_positions[sender] = position
                self.peer_positions[sender] = position
            if not self.roster_ready:
                if len(self.known_start_positions) == len(self.peers) + 1:
                    self.roster_ready = True
                    self.activate_exploration()
            return

        if kind == 'TARGET_FOUND':
            self.learn_target(tuple(content['position']))
            if self.request is not None and self.status != 'MOVING':
                self.cancel_request()
            if self.request is None and self.status != 'MOVING':
                self.request_next_cell()
            return

        if kind == 'POSITION_UPDATE':
            self.peer_positions[sender] = tuple(content['cell'])
            self.peer_requests.pop(sender, None)
            self.blocked_cells.clear()
            self.release_deferred()
            if self.request is None and self.status not in ('MOVING', 'COMPLETED', 'STALLED'):
                self.request_next_cell()
            return

        if kind == 'CELL_CANCEL':
            self.peer_requests.pop(sender, None)
            self.deferred = [entry for entry in self.deferred
                             if not (entry[0] == sender and entry[1] == content['number'])]
            if self.request is None and self.status not in ('MOVING', 'COMPLETED', 'STALLED'):
                self.request_next_cell()
            return

        if kind == 'CELL_REQUEST':
            cell = tuple(content['cell'])
            self.peer_requests[sender] = cell
            other_priority = (content['stamp'], sender)
            my_priority = None
            if self.request is not None:
                my_priority = (self.request['stamp'], self.robot_id)
            deny = cell == self.get_position()
            if self.request is not None and cell == self.request['cell']:
                if self.status == 'MOVING' or my_priority < other_priority:
                    deny = True
            if deny:
                entry = (sender, content['number'], cell)
                if entry not in self.deferred:
                    self.deferred.append(entry)
            else:
                self.send(sender, 'CELL_GRANT', {'number': content['number']})
            return

        if kind == 'CELL_GRANT':
            if self.request is None or content['number'] != self.request['number']:
                return
            if sender in self.waiting_for:
                self.waiting_for.remove(sender)
            if not self.waiting_for and self.status == 'REQUESTING':
                self.begin_move()
            return

        if kind == 'RETRY':
            if content['generation'] != self.retry_generation:
                return
            if self.status in ('MOVING', 'COMPLETED', 'STALLED', 'SEARCH_DONE'):
                return
            self.retries_without_move += 1
            if self.request is not None:
                self.cancel_request()
            self.request_next_cell()
            return

    def release_deferred(self):
        outstanding = []
        for sender, number, cell in self.deferred:
            if cell == self.get_position():
                outstanding.append((sender, number, cell))
            elif self.request is not None and cell == self.request['cell']:
                outstanding.append((sender, number, cell))
            else:
                self.send(sender, 'CELL_GRANT', {'number': number})
        self.deferred = outstanding

    def complete_move(self, row, col):
        if self.total_move_limit is None:
            self.total_move_limit = 12 * self.grid.length * self.grid.breadth
        if self.mode == 'SEARCH':
            self.search_steps_for_waypoint += 1
            if self.search_steps_for_waypoint > 2 * (self.grid.length + self.grid.breadth):
                # Do not oscillate indefinitely around one blocked waypoint.
                self.search_index += 1
                self.search_steps_for_waypoint = 0
        self.row, self.col = row, col
        self.moves_completed += 1
        self.request = None
        self.waiting_for = []
        self.status = 'WAITING'
        self.retries_without_move = 0
        self.blocked_cells.clear()
        self.broadcast('POSITION_UPDATE', {'cell': self.get_position()})
        self.release_deferred()
        self.request_next_cell()
