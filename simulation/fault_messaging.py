from simulation.messaging import Messaging


class FaultMessaging(Messaging):
    """Deterministic transport faults for reproducible tests, not a robot coordinator."""

    def __init__(self, engine, message_delay=0.01):
        super().__init__(engine, message_delay)
        self.duplicate_types = set()
        self.drop_types = set()
        self.extra_delays = {}
        self.crashed = set()
        self.sent = 0
        self.dropped = 0
        self.duplicates = 0

    def crash(self, robot_id):
        if robot_id not in self.robots:
            raise ValueError("Unknown robot")
        self.crashed.add(robot_id)

    def send_message(self, sender_id, receiver_id, message_type, content):
        if sender_id not in self.robots or receiver_id not in self.robots:
            raise ValueError("Unknown robot")
        self.sent += 1
        if sender_id in self.crashed or message_type in self.drop_types:
            self.dropped += 1
            return

        message = {
            "sender": sender_id,
            "receiver": receiver_id,
            "type": message_type,
            "content": content.copy() if isinstance(content, dict) else content
        }
        delay = self.message_delay + self.extra_delays.get(message_type, 0)
        self.engine.schedule_event(delay, "MESSAGE_DELIVERY", message)

        if message_type in self.duplicate_types:
            duplicate = message.copy()
            if isinstance(duplicate["content"], dict):
                duplicate["content"] = duplicate["content"].copy()
            self.engine.schedule_event(delay + 0.005, "MESSAGE_DELIVERY", duplicate)
            self.duplicates += 1

    def deliver_message(self, message):
        if message["receiver"] in self.crashed:
            self.dropped += 1
            return
        super().deliver_message(message)
