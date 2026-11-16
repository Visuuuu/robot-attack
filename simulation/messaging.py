class Messaging:

    def __init__(self, engine, message_delay=0.01):
        if message_delay <= 0:
            raise ValueError("Message delay must be positive")

        self.engine = engine
        self.message_delay = message_delay
        self.robots = {}

    def register_robot(self, robot):
        robot_id = robot.robot_id

        if robot_id in self.robots:
            raise ValueError("Robot ID already registered")

        self.robots[robot_id] = robot

    def send_message(self, sender_id, receiver_id, message_type, content):

        if sender_id not in self.robots:
            raise ValueError("Unknown sender")

        if receiver_id not in self.robots:
            raise ValueError("Unknown receiver")

        message = {
            "sender": sender_id,
            "receiver": receiver_id,
            "type": message_type,
            "content": content
        }

        self.engine.schedule_event(
            self.message_delay,
            "MESSAGE_DELIVERY",
            message
        )

    def deliver_message(self, message):
        receiver_id = message["receiver"]
        receiver = self.robots[receiver_id]

        receiver.receive_message(message)
