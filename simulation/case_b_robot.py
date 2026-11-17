from simulation.reservation_robot import ReservationRobot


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
