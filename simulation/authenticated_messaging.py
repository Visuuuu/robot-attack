"""Identity-bound transport for Case D simulation.

Only registered robot objects may originate messages.  This models a trusted
radio channel; it does not provide cryptographic security on real networks.
"""

from simulation.messaging import Messaging


class AuthenticatedMessaging(Messaging):
    authenticated = True

    def send_message(self, sender, receiver_id, message_type, content):
        # A claimed ID is not proof of identity.  The caller must supply the
        # exact robot instance previously registered with the transport.
        robot_id = getattr(sender, "robot_id", None)
        if robot_id is None or self.robots.get(robot_id) is not sender:
            raise PermissionError("Sender identity not authenticated")

        return super().send_message(robot_id, receiver_id, message_type, content)
