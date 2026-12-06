from simulation.reservation_robot import ReservationRobot
from simulation.robot import Robot


class CaseDDefender(ReservationRobot):
    """Constrained Case D defender: direct messaging, quorum-checked target claims.

    Assumes an authenticated sender ID, at most one Byzantine robot among five,
    and an initial exploration step toward the grid's geometric center.
    """

    def __init__(self, robot_id, row, col):
        super().__init__(robot_id, row, col)
        self.grid = None
        self.sensor = None
        self.claims = {}
        self.known_positions = {robot_id: (row, col)}
        self.equivocations = 0
        self.sensed_target = None
        self.accepted_target = None
        self.search_done = False
        # Robot-local failure detector: bounded progress retries, not a global clock.
        self.retry_generation = 0
        self.retries_without_move = 0
        self.max_retries = 6
        self.retry_delay = 1.5  # movement takes one unit; messages normally 0.01
        self.timeouts = 0
        self.move_denials = 0
        self.cancelled_requests = 0
        self.pending_retry_event = None
        # One active grant per cell: a benign voter never grants two
        # competing reservations for the same destination simultaneously.
        self.grant_locks = {}  # cell -> (requester_id, request_number)
        self.conflicting_grants_deferred = 0

    def configure_defense(self, engine, messaging, peers, grid, sensor):
        self.configure(engine, messaging, peers)
        self.grid = grid
        self.sensor = sensor

    def start(self):
        self.broadcast("START_POSITION", {"position": self.get_position()})
        self.status = "EXPLORING"
        self.request_next_cell()

    def choose_next_position(self):
        if self.search_done:
            return None
        # Grid-center exploration heuristic; does not inspect the target.
        center_row = (self.grid.length + 1) // 2
        center_col = (self.grid.breadth + 1) // 2
        if self.row < center_row:
            return (self.row + 1, self.col)
        if self.row > center_row:
            return (self.row - 1, self.col)
        if self.col < center_col:
            return (self.row, self.col + 1)
        if self.col > center_col:
            return (self.row, self.col - 1)
        return None

    def record_claim(self, sender, position):
        if sender in self.claims:
            if self.claims[sender] != position:
                self.equivocations += 1
            return
        self.claims[sender] = position
        self.check_quorum()

    def check_quorum(self):
        if self.accepted_target is not None:
            return
        # For f=1 require 2f+1 independent claims. Benign robots claim
        # only locations they verified with their adjacency sensor.
        for position in self.claims.values():
            count = 0
            for other_position in self.claims.values():
                if position == other_position:
                    count += 1
            if count >= 3:
                self.accepted_target = position
                self.set_target_position(position[0], position[1])
                if self.sensed_target == position:
                    self.status = "GUARDING"
                else:
                    self.status = "TARGET_KNOWN"
                return

    def cancel_pending_retry(self):
        if self.pending_retry_event is not None:
            self.engine.cancel_event(self.pending_retry_event)
            self.pending_retry_event = None

    def schedule_retry(self):
        """Request a local timer event; no robot reads the simulator clock."""
        self.cancel_pending_retry()
        self.retry_generation += 1
        self.pending_retry_event = self.engine.schedule_event(
            self.retry_delay,
            "MESSAGE_DELIVERY",
            {
                "sender": self.robot_id,
                "receiver": self.robot_id,
                "type": "CASE_D_RETRY",
                "content": {"clock": self.clock, "generation": self.retry_generation},
            },
        )

    def cancel_request(self):
        """Revoke an old request and release grants it may be blocking."""
        if self.request is None:
            return
        number = self.request["number"]
        self.broadcast("CELL_CANCEL", {"number": number})
        self.request = None
        self.waiting_for = []
        self.cancelled_requests += 1
        self.status = "WAITING"
        self.release_deferred()

    def request_next_cell(self):
        if self.search_done or self.status in ("MOVING", "STALLED") or self.request is not None:
            return
        if self.retries_without_move >= self.max_retries:
            self.status = "STALLED"
            return
        cell = self.choose_next_position()
        if cell is None:
            self.status = "WAITING_FOR_QUORUM"
            return
        super().request_next_cell()
        if self.status == "REQUESTING":
            self.schedule_retry()

    def begin_move(self):
        if self.request is None or self.status != "REQUESTING":
            return
        try:
            self.engine.request_move(self, *self.request["cell"])
        except ValueError:
            # The engine enforces physical occupancy only; the robot must
            # decide to withdraw and retry rather than treat denial as progress.
            self.move_denials += 1
            self.retries_without_move += 1
            self.cancel_request()
            self.schedule_retry()
            return
        self.status = "MOVING"
        self.cancel_pending_retry()
        self.retry_generation += 1  # discard outstanding request timeouts

    def on_retry(self, generation):
        if generation != self.retry_generation or self.search_done or self.status == "STALLED":
            return
        if self.status == "MOVING":
            return
        self.pending_retry_event = None
        if self.request is not None:
            self.timeouts += 1
            self.retries_without_move += 1
            self.cancel_request()
        # No progress has occurred: retry with a new request number so stale
        # CELL_GRANT messages cannot authorize the replacement request.
        self.request_next_cell()

    def release_grant(self, sender, number=None, vacated_cell=None):
        for cell, owner in list(self.grant_locks.items()):
            if owner[0] != sender:
                continue
            if number is not None and owner[1] != number:
                continue
            if vacated_cell is not None and tuple(vacated_cell) == tuple(cell):
                # A peer now occupies its granted destination: preserve lock.
                continue
            del self.grant_locks[cell]
        self.release_deferred()

    def receive_cell_request(self, message):
        sender = message["sender"]
        content = message["content"]
        cell = tuple(content["cell"])
        number = content["number"]
        self.clock = max(self.clock, content["clock"]) + 1
        other_priority = (content["stamp"], sender)
        mine = (self.request["stamp"], self.robot_id) if self.request else None
        blocked_by_me = cell == self.get_position() or (
            self.request is not None and cell == tuple(self.request["cell"])
            and (self.status == "MOVING" or mine < other_priority)
        )
        existing = self.grant_locks.get(cell)
        if blocked_by_me or (existing is not None and existing != (sender, number)):
            entry = (sender, number, cell)
            if entry not in self.deferred:
                self.deferred.append(entry)
                if existing is not None:
                    self.conflicting_grants_deferred += 1
            return
        self.grant_locks[cell] = (sender, number)
        self.send(sender, "CELL_GRANT", {"number": number})

    def release_deferred(self):
        retained = []
        for sender, number, cell in self.deferred:
            mine = (self.request["stamp"], self.robot_id) if self.request else None
            # Deferred request timestamps are not retained in the legacy tuple.
            # Conservatively defer while our own request targets the same cell.
            blocked = (cell == self.get_position() or
                       (self.request is not None and tuple(self.request["cell"]) == tuple(cell)) or
                       (cell in self.grant_locks and self.grant_locks[cell] != (sender, number)))
            if blocked:
                retained.append((sender, number, cell))
            else:
                self.grant_locks[cell] = (sender, number)
                self.send(sender, "CELL_GRANT", {"number": number})
        self.deferred = retained

    def receive_message(self, message):
        kind = message["type"]
        if kind == "CELL_REQUEST":
            self.inbox.append(message)
            self.receive_cell_request(message)
            return
        if kind == "POSITION_UPDATE":
            self.inbox.append(message)
            content = message["content"]
            self.clock = max(self.clock, content["clock"]) + 1
            self.release_grant(message["sender"], vacated_cell=content["cell"])
            return
        if kind == "CASE_D_RETRY":
            if message["sender"] == self.robot_id:
                self.on_retry(message["content"]["generation"])
            return
        if kind == "CELL_CANCEL":
            self.inbox.append(message)
            sender = message["sender"]
            content = message["content"]
            self.clock = max(self.clock, content["clock"]) + 1
            if sender not in self.peers:
                return
            self.deferred = [item for item in self.deferred
                             if not (item[0] == sender and item[1] == content["number"])]
            self.release_grant(sender, number=content["number"])
            return
        if kind == "TARGET_CLAIM" or kind == "START_POSITION":
            self.inbox.append(message)
            sender = message["sender"]
            content = message["content"]
            self.clock = max(self.clock, content["clock"]) + 1
            if sender not in self.peers:
                return
            if kind == "TARGET_CLAIM":
                self.record_claim(sender, content["position"])
            else:
                if sender in self.known_positions:
                    if self.known_positions[sender] != content["position"]:
                        self.equivocations += 1
                else:
                    self.known_positions[sender] = content["position"]
            return
        if kind == "CELL_GRANT":
            # Byzantine quorum: of 5 members, require 4 votes including self.
            # Therefore 3 distinct peer grants are sufficient; R5 can remain silent.
            self.inbox.append(message)
            content = message["content"]
            sender = message["sender"]
            self.clock = max(self.clock, content["clock"]) + 1
            if self.request is None or self.status != "REQUESTING":
                return
            if content["number"] != self.request["number"]:
                return
            if sender in self.waiting_for:
                self.waiting_for.remove(sender)
            if len(self.waiting_for) <= 1:
                self.begin_move()
            return
        super().receive_message(message)

    def complete_move(self, row, col):
        self.row = row
        self.col = col
        self.moves_completed += 1
        self.retries_without_move = 0
        self.cancel_pending_retry()
        self.retry_generation += 1
        self.search_done = True
        self.request = None
        self.status = "WAITING_FOR_QUORUM"
        self.broadcast("POSITION_UPDATE", {"cell": self.get_position()})
        self.release_deferred()
        observation = self.sensor.scan(self)
        if observation is not None:
            self.sensed_target = observation
            self.record_claim(self.robot_id, observation)
            self.broadcast("TARGET_CLAIM", {"position": observation})
        self.check_quorum()


class ByzantineRobot(Robot):
    """Fault-injection robot: sends false/equivocating messages and moves physically."""

    def __init__(self, robot_id, row, col):
        super().__init__(robot_id, row, col)
        self.messaging = None
        self.sent = 0
        self.moves_completed = 0

    def configure_attacker(self, messaging):
        self.messaging = messaging

    def send_attack(self, receiver_id, message_type, position):
        self.messaging.send_message(
            self if getattr(self.messaging, "authenticated", False) else self.robot_id,
            receiver_id,
            message_type,
            {"position": position, "clock": self.sent + 1}
        )
        self.sent += 1

    def receive_message(self, message):
        self.inbox.append(message)

    def complete_move(self, row, col):
        self.row = row
        self.col = col
        self.moves_completed += 1
