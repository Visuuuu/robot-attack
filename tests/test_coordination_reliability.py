import unittest

from simulation.engine import SimulationEngine
from simulation.grid import Grid
from simulation.target import Target
from simulation.fault_messaging import FaultMessaging
from simulation.reliable_reservation_robot import ReliableReservationRobot
from simulation.robot import Robot


class TestCoordinationReliability(unittest.TestCase):

    def setUp(self):
        self.engine = SimulationEngine()
        self.engine.set_environment(Grid(5, 5), Target(4, 4))
        self.network = FaultMessaging(self.engine, 0.01)
        self.engine.set_messaging(self.network)

    def make_robot(self, robot_id, position, peers, goal):
        robot = ReliableReservationRobot(robot_id, *position)
        self.engine.register_robot(robot)
        self.network.register_robot(robot)
        robot.configure(self.engine, self.network, peers)
        robot.assigned_position = goal
        return robot

    def test_duplicate_cell_requests_are_ignored(self):
        self.network.duplicate_types.add("CELL_REQUEST")
        r1 = self.make_robot("R1", (1, 2), ["R2"], (2, 2))
        r2 = self.make_robot("R2", (2, 1), ["R1"], (2, 2))
        r1.start()
        r2.start()
        self.engine.run()
        self.assertEqual(r1.get_position(), (2, 2))
        self.assertEqual(r2.get_position(), (2, 1))
        self.assertEqual(r2.status, "REQUESTING")
        self.assertEqual(len(r1.deferred), 1)
        self.assertEqual(self.network.duplicates, 2)

    def test_duplicate_grants_do_not_grant_early(self):
        self.network.duplicate_types.add("CELL_GRANT")
        r1 = self.make_robot("R1", (1, 1), ["R2", "R3"], (2, 1))
        r2 = self.make_robot("R2", (1, 4), ["R1", "R3"], (1, 4))
        r3 = self.make_robot("R3", (5, 5), ["R1", "R2"], (5, 5))
        self.network.crash("R3")
        r1.start()
        self.engine.run()
        self.assertEqual(r1.get_position(), (1, 1))
        self.assertEqual(r1.status, "REQUESTING")
        self.assertIn("R3", r1.waiting_for)

    def test_delayed_messages_advance_simulated_time(self):
        self.network.extra_delays["CELL_REQUEST"] = 0.2
        r1 = self.make_robot("R1", (1, 1), ["R2"], (2, 1))
        r2 = self.make_robot("R2", (5, 5), ["R1"], (5, 5))
        r1.start()
        self.engine.run()
        self.assertEqual(r1.get_position(), (2, 1))
        self.assertAlmostEqual(self.engine.current_time, 1.23)

    def test_dropped_grant_blocks_progress_without_collision(self):
        self.network.drop_types.add("CELL_GRANT")
        r1 = self.make_robot("R1", (1, 1), ["R2"], (2, 1))
        r2 = self.make_robot("R2", (5, 5), ["R1"], (5, 5))
        r1.start()
        self.engine.run()
        self.assertEqual(r1.get_position(), (1, 1))
        self.assertEqual(r1.status, "REQUESTING")
        self.assertEqual(self.network.dropped, 1)
        self.assertEqual(len(self.engine.moving_robots), 0)

    def test_crashed_peer_blocks_all_reply_protocol(self):
        r1 = self.make_robot("R1", (1, 1), ["R2"], (2, 1))
        r2 = self.make_robot("R2", (5, 5), ["R1"], (5, 5))
        self.network.crash("R2")
        r1.start()
        self.engine.run()
        self.assertEqual(r1.status, "REQUESTING")
        self.assertEqual(r1.moves_completed, 0)

    def test_out_of_order_delivery_is_reproducible(self):
        class InboxRobot(Robot):
            def receive_message(self, message):
                self.inbox.append(message)

        sender = InboxRobot("S", 1, 1)
        receiver = InboxRobot("R", 5, 5)
        self.network.register_robot(sender)
        self.network.register_robot(receiver)
        self.network.extra_delays["SLOW"] = 0.3
        self.network.send_message("S", "R", "SLOW", {"clock": 1})
        self.network.send_message("S", "R", "FAST", {"clock": 2})
        self.engine.run()
        self.assertEqual(
            [message["type"] for message in receiver.inbox],
            ["FAST", "SLOW"]
        )

    def test_nonconflicting_robots_can_move_concurrently(self):
        r1 = self.make_robot("R1", (1, 1), ["R2"], (2, 1))
        r2 = self.make_robot("R2", (5, 5), ["R1"], (5, 4))
        r1.start()
        r2.start()
        self.engine.run()
        self.assertEqual(r1.get_position(), (2, 1))
        self.assertEqual(r2.get_position(), (5, 4))
        self.assertAlmostEqual(self.engine.current_time, 1.03)


if __name__ == "__main__":
    unittest.main()
