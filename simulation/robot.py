"""Consolidated simulation.robot implementation; protocol definitions retained from the course release."""


# ---- robot ----
from simulation.world import calculate_assignment


class Robot:

    def __init__(self, robot_id, row, col):
        self.robot_id = robot_id
        self.row = row
        self.col = col

        self.status = "WAITING"

        self.target_position = None
        self.assigned_position = None

        self.known_start_positions = {}
        self.assignment_map = {}

        self.inbox = []
        self.has_token = False
        self.messaging = None

        self.next_token_robot = None

        # Automatic movement settings
        self.engine = None
        self.auto_move = False
        self.next_robot_id = None
        self.total_robots = 0
        self.completed_robots = []

        self.moves_completed = 0

    def get_position(self):
        return (self.row, self.col)

    def set_target_position(self, row, col):
        self.target_position = (row, col)

    def set_known_start_positions(self, positions):
        self.known_start_positions = positions.copy()

    def set_assigned_position(self, row, col):
        self.assigned_position = (row, col)

    def set_status(self, status):
        self.status = status

    def set_messaging(self, messaging):
        self.messaging = messaging

    def calculate_my_assignment(self, grid):

        if self.target_position is None:
            raise ValueError("Target location is unknown")

        self.assignment_map = calculate_assignment(
            self.known_start_positions,
            self.target_position,
            grid
        )

        if self.robot_id in self.assignment_map:
            self.assigned_position = self.assignment_map[self.robot_id]
        else:
            self.assigned_position = None

        return self.assigned_position

    def enable_auto_movement(self, engine, next_robot_id, total_robots):

        self.engine = engine
        self.next_robot_id = next_robot_id
        self.total_robots = total_robots
        self.auto_move = True

    def receive_message(self, message):
        self.inbox.append(message)

        print(
            self.robot_id,
            "received",
            message["type"],
            "from",
            message["sender"]
        )

        if message["type"] == "TOKEN":

            self.has_token = True

            content = message["content"]

            if isinstance(content, list):
                self.completed_robots = content.copy()

            print(self.robot_id, "now holds the token")

            if self.auto_move:
                self.take_turn()

    def pass_token(self, next_robot_id):

        if not self.has_token:
            print(self.robot_id, "cannot pass token")
            return False

        if self.messaging is None:
            raise ValueError("Messaging is not configured")

        if next_robot_id == self.robot_id:
            raise ValueError("Cannot pass token to self")

        # Mark this robot completed if it reached its goal
        if self.status == "COMPLETED":
            if self.robot_id not in self.completed_robots:
                self.completed_robots.append(self.robot_id)

        message_content = self.completed_robots.copy()

        self.messaging.send_message(
            self.robot_id,
            next_robot_id,
            "TOKEN",
            message_content
        )

        self.has_token = False

        print(
            self.robot_id,
            "passed token to",
            next_robot_id
        )

        return True

    def choose_next_position(self):

        if self.assigned_position is None:
            return None

        target_row, target_col = self.assigned_position

        if self.row < target_row:
            return (self.row + 1, self.col)

        if self.row > target_row:
            return (self.row - 1, self.col)

        if self.col < target_col:
            return (self.row, self.col + 1)

        if self.col > target_col:
            return (self.row, self.col - 1)

        return None

    def start_move(self, engine, next_robot_id):

        if not self.has_token:
            return False

        if self.status == "MOVING":
            return False

        next_position = self.choose_next_position()

        if next_position is None:
            return False

        row, col = next_position

        engine.request_move(self, row, col)

        self.status = "MOVING"
        self.next_token_robot = next_robot_id

        print(
            self.robot_id,
            "started moving to",
            next_position
        )

        return True

    def take_turn(self):

        if not self.has_token:
            return

        # Check if the robot has already reached its goal
        if self.get_position() == self.assigned_position:
            self.status = "COMPLETED"

        if self.status == "COMPLETED":

            if self.robot_id not in self.completed_robots:
                self.completed_robots.append(self.robot_id)

            self.finish_turn()
            return

        # Make one movement while holding the token
        moved = self.start_move(
            self.engine,
            self.next_robot_id
        )

        if not moved:
            raise ValueError(
                self.robot_id + " could not start its move"
            )

    def finish_turn(self):

        if self.status == "COMPLETED":
            if self.robot_id not in self.completed_robots:
                self.completed_robots.append(self.robot_id)

        if len(self.completed_robots) == self.total_robots:
            print("All robots have completed their assignments!")
            return

        self.pass_token(self.next_robot_id)

    def complete_move(self, row, col):

        self.row = row
        self.col = col

        self.moves_completed += 1
        self.status = "WAITING"

        if self.get_position() == self.assigned_position:
            self.status = "COMPLETED"

        print(
            self.robot_id,
            "completed move to",
            self.get_position()
        )

        if self.auto_move:
            self.finish_turn()

        elif self.next_token_robot is not None:
            next_robot = self.next_token_robot
            self.next_token_robot = None
            self.pass_token(next_robot)

    def show_info(self):
        print("Robot:", self.robot_id)
        print("Position:", self.get_position())
        print("Status:", self.status)
        print("Target:", self.target_position)
        print("Assigned Position:", self.assigned_position)
        print("Has Token:", self.has_token)
        print("-----------------------")


# ---- reservation_robot ----
class ReservationRobot(Robot):

    def __init__(self, robot_id, row, col):
        super().__init__(robot_id, row, col)

        self.clock = 0
        self.engine = None
        self.messaging = None
        self.peers = []

        self.request_number = 0
        self.request = None
        self.waiting_for = []
        self.deferred = []

        self.moves_completed = 0
        self.messages_sent = 0

    def configure(self, engine, messaging, peer_ids):
        self.engine = engine
        self.messaging = messaging
        self.peers = peer_ids.copy()

    def send(self, receiver, message_type, content):
        self.clock += 1

        data = content.copy()
        data["clock"] = self.clock

        self.messaging.send_message(
            self if getattr(self.messaging, "authenticated", False) else self.robot_id,
            receiver,
            message_type,
            data
        )

        self.messages_sent += 1

    def broadcast(self, message_type, content):
        for peer in self.peers:
            self.send(peer, message_type, content)

    def start(self):
        if self.assigned_position is None:
            self.status = "COMPLETED"
            return

        self.request_next_cell()

    def request_next_cell(self):
        next_cell = self.choose_next_position()

        if next_cell is None:
            self.status = "COMPLETED"
            return

        self.clock += 1
        self.request_number += 1

        self.request = {
            "cell": next_cell,
            "stamp": self.clock,
            "number": self.request_number
        }

        self.waiting_for = self.peers.copy()
        self.status = "REQUESTING"

        self.broadcast("CELL_REQUEST", self.request)

        if not self.waiting_for:
            self.begin_move()

    def receive_message(self, message):
        self.inbox.append(message)

        content = message["content"]
        sender = message["sender"]

        self.clock = max(
            self.clock,
            content["clock"]
        ) + 1

        if message["type"] == "CELL_REQUEST":
            cell = content["cell"]

            other_priority = (
                content["stamp"],
                sender
            )

            my_priority = None

            if self.request is not None:
                my_priority = (
                    self.request["stamp"],
                    self.robot_id
                )

            must_wait = cell == self.get_position()

            if self.request is not None:
                if cell == self.request["cell"]:
                    if (
                        self.status == "MOVING"
                        or my_priority < other_priority
                    ):
                        must_wait = True

            if must_wait:
                self.deferred.append(
                    (sender, content["number"], cell)
                )
            else:
                self.send(
                    sender,
                    "CELL_GRANT",
                    {"number": content["number"]}
                )

        elif message["type"] == "CELL_GRANT":

            if self.request is None:
                return

            if content["number"] != self.request["number"]:
                return

            if sender in self.waiting_for:
                self.waiting_for.remove(sender)

            if not self.waiting_for:
                if self.status == "REQUESTING":
                    self.begin_move()

        elif message["type"] == "POSITION_UPDATE":
            self.release_deferred()

    def begin_move(self):
        cell = self.request["cell"]

        self.engine.request_move(
            self,
            cell[0],
            cell[1]
        )

        self.status = "MOVING"

    def release_deferred(self):
        still_waiting = []

        for sender, number, cell in self.deferred:

            if cell == self.get_position():
                still_waiting.append(
                    (sender, number, cell)
                )

            elif (
                self.request is not None
                and cell == self.request["cell"]
            ):
                still_waiting.append(
                    (sender, number, cell)
                )

            else:
                self.send(
                    sender,
                    "CELL_GRANT",
                    {"number": number}
                )

        self.deferred = still_waiting

    def complete_move(self, row, col):
        self.row = row
        self.col = col

        self.moves_completed += 1
        self.request = None
        self.status = "WAITING"

        self.broadcast(
            "POSITION_UPDATE",
            {"cell": self.get_position()}
        )

        self.release_deferred()
        self.request_next_cell()


# ---- reliable_reservation_robot ----
class ReliableReservationRobot(ReservationRobot):
    """Reservation robot that ignores repeated requests for the same request ID."""

    def __init__(self, robot_id, row, col):
        super().__init__(robot_id, row, col)
        self.seen_cell_requests = set()

    def receive_message(self, message):
        if message["type"] == "CELL_REQUEST":
            sender = message["sender"]
            number = message["content"]["number"]
            request_id = (sender, number)
            if request_id in self.seen_cell_requests:
                return
            self.seen_cell_requests.add(request_id)
        super().receive_message(message)
