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

    def receive_message(self, message):
        kind = message["type"]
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
            self.robot_id,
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
