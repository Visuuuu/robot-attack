from simulation.robot import Robot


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
