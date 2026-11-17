from simulation.assignment import calculate_assignment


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

        # Token-related information
        self.has_token = False
        self.messaging = None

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
            print(self.robot_id, "now holds the token")

    def pass_token(self, next_robot_id):

        if not self.has_token:
            print(self.robot_id, "cannot pass token")
            return False

        if self.messaging is None:
            raise ValueError("Messaging is not configured")

        if next_robot_id == self.robot_id:
            raise ValueError("Cannot pass token to self")

        # Send the token through the messaging system
        self.messaging.send_message(
            self.robot_id,
            next_robot_id,
            "TOKEN",
            "Movement permission"
        )

        # Sender no longer holds the token
        self.has_token = False

        print(
            self.robot_id,
            "passed token to",
            next_robot_id
        )

        return True

    def show_info(self):
        print("Robot:", self.robot_id)
        print("Position:", self.get_position())
        print("Status:", self.status)
        print("Target:", self.target_position)
        print("Assigned Position:", self.assigned_position)
        print("Has Token:", self.has_token)
        print("-----------------------")
