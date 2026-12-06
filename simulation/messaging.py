"""Consolidated simulation.messaging implementation; protocol definitions retained from the course release."""


# ---- messaging ----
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


# ---- fault_messaging ----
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


# ---- authenticated_messaging ----
# Identity-bound transport for Case D simulation.
# 
# Only registered robot objects may originate messages.  This models a trusted
# radio channel; it does not provide cryptographic security on real networks.



class AuthenticatedMessaging(Messaging):
    authenticated = True

    def send_message(self, sender, receiver_id, message_type, content):
        # A claimed ID is not proof of identity.  The caller must supply the
        # exact robot instance previously registered with the transport.
        robot_id = getattr(sender, "robot_id", None)
        if robot_id is None or self.robots.get(robot_id) is not sender:
            raise PermissionError("Sender identity not authenticated")

        return super().send_message(robot_id, receiver_id, message_type, content)


# ---- authenticated_fault_messaging ----
# Adversarial network for tests: authentication preserved through fault injection.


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
