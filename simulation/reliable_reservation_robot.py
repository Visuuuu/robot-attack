from simulation.reservation_robot import ReservationRobot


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
