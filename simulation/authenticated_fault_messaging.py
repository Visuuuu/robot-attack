"""Adversarial network for tests: authentication preserved through fault injection."""
from simulation.authenticated_messaging import AuthenticatedMessaging


class AuthenticatedFaultMessaging(AuthenticatedMessaging):
    def __init__(self, engine, message_delay=0.01):
        super().__init__(engine, message_delay)
        self.drop_types = set()
        self.duplicate_types = set()
        self.extra_delays = {}
        self.crashed = set()
        self.dropped = 0
        self.duplicated = 0

    def crash(self, robot_id):
        if robot_id not in self.robots:
            raise ValueError("Unknown robot")
        self.crashed.add(robot_id)

    def send_message(self, sender, receiver_id, message_type, content):
        robot_id = getattr(sender, "robot_id", None)
        if robot_id is None or self.robots.get(robot_id) is not sender:
            raise PermissionError("Sender identity not authenticated")
        if receiver_id not in self.robots:
            raise ValueError("Unknown receiver")
        if robot_id in self.crashed or message_type in self.drop_types:
            self.dropped += 1
            return
        data = {
            "sender": robot_id, "receiver": receiver_id,
            "type": message_type,
            "content": content.copy() if isinstance(content, dict) else content,
        }
        delay = self.message_delay + self.extra_delays.get(message_type, 0)
        if delay <= 0:
            raise ValueError("Non-positive delivery delay")
        self.engine.schedule_event(delay, "MESSAGE_DELIVERY", data)
        if message_type in self.duplicate_types:
            duplicate = {**data}
            duplicate["content"] = data["content"].copy() if isinstance(data["content"],dict) else data["content"]
            self.engine.schedule_event(delay+0.005, "MESSAGE_DELIVERY", duplicate)
            self.duplicated += 1

    def deliver_message(self, message):
        if message["receiver"] in self.crashed:
            self.dropped += 1
            return
        return super().deliver_message(message)
