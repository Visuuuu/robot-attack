from simulation.case_b_robot import CaseBRobot


class CaseCRobot(CaseBRobot):
    """Case C robot: starts knowing its own position, not peer positions or target."""

    def __init__(self, robot_id, row, col):
        super().__init__(robot_id, row, col)
        self.known_start_positions = {robot_id: (row, col)}
        self.roster_ready = False
        self.roster_conflicts = 0

    def start(self):
        # Peer IDs are known for addressing; peer positions are NOT provided.
        self.broadcast("START_POSITION", {"position": self.get_position()})
        self.status = "SEARCHING"
        self.request_next_cell()

    def learn_target(self, target_position):
        if self.target_position is not None:
            if self.target_position != target_position:
                raise ValueError("Conflicting target discoveries")
            return

        self.set_target_position(target_position[0], target_position[1])
        if len(self.known_start_positions) == len(self.peers) + 1:
            self.activate_assignment()
        else:
            self.mode = "WAITING_FOR_ROSTER"

    def activate_assignment(self):
        self.roster_ready = True
        self.calculate_my_assignment(self.grid)
        self.mode = "SURROUND"

    def choose_next_position(self):
        if self.mode == "WAITING_FOR_ROSTER":
            return None
        return super().choose_next_position()

    def request_next_cell(self):
        if self.mode == "WAITING_FOR_ROSTER":
            return
        super().request_next_cell()

    def receive_message(self, message):
        if message["type"] == "START_POSITION":
            self.inbox.append(message)
            content = message["content"]
            sender = message["sender"]
            self.clock = max(self.clock, content["clock"]) + 1
            position = content["position"]

            if sender not in self.peers:
                raise ValueError("Unknown peer")
            if sender in self.known_start_positions:
                if self.known_start_positions[sender] != position:
                    self.roster_conflicts += 1
                    raise ValueError("Conflicting initial positions")
            else:
                self.known_start_positions[sender] = position

            if self.target_position is not None:
                if self.mode == "WAITING_FOR_ROSTER":
                    if len(self.known_start_positions) == len(self.peers) + 1:
                        self.activate_assignment()
                        if self.request is None and self.status != "MOVING":
                            self.request_next_cell()
            return

        super().receive_message(message)
