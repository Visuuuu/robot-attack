"""Case D bounded recovery tests; failures must not silently count as success."""
import contextlib
import io
import unittest

from case_d_hardened import run_hardened_case_d
from simulation.authenticated_messaging import AuthenticatedMessaging
from simulation.case_d_hardened import HardenedCaseDDefender
from simulation.engine import SimulationEngine
from simulation.grid import Grid
from simulation.robot import Robot
from simulation.sensor import TargetSensor
from simulation.target import Target


class PassiveRobot(Robot):
    """A silent registered participant, simulating a nonresponsive peer."""

    def receive_message(self, message):
        self.inbox.append(message)


class RespondAfterFirst(PassiveRobot):
    def __init__(self, robot_id, row, col, network):
        super().__init__(robot_id, row, col)
        self.network = network

    def receive_message(self, message):
        super().receive_message(message)
        if message['type'] == 'CELL_REQUEST' and message['content']['number'] >= 2:
            self.network.send_message(
                self, message['sender'], 'CELL_GRANT',
                {'number': message['content']['number'], 'clock': 20},
            )


class CaseDRecoveryTests(unittest.TestCase):
    def make_setup(self, block_destination=False):
        engine = SimulationEngine()
        grid = Grid(7, 7)
        target = Target(4, 4)
        engine.set_environment(grid, target)
        network = AuthenticatedMessaging(engine, 0.01)
        engine.set_messaging(network)
        defender = HardenedCaseDDefender('R1', 2, 4)
        engine.register_robot(defender)
        network.register_robot(defender)
        positions = {'R2': (3, 4) if block_destination else (1, 1),
                     'R3': (1, 7), 'R4': (7, 1), 'R5': (7, 7)}
        for peer_id, (row, col) in positions.items():
            peer = PassiveRobot(peer_id, row, col)
            engine.register_robot(peer)
            network.register_robot(peer)
        defender.configure_defense(engine, network, list(positions), grid, TargetSensor(target))
        return defender, engine, network

    def run_engine(self, engine):
        with contextlib.redirect_stdout(io.StringIO()):
            engine.run()

    def test_temporary_silence_recovers_on_new_request(self):
        engine = SimulationEngine()
        grid = Grid(7, 7)
        target = Target(4, 4)
        engine.set_environment(grid, target)
        network = AuthenticatedMessaging(engine, 0.01)
        engine.set_messaging(network)
        defender = HardenedCaseDDefender('R1', 2, 4)
        engine.register_robot(defender)
        network.register_robot(defender)
        for peer_id, row, col in [('R2', 1, 1), ('R3', 1, 7),
                                  ('R4', 7, 1), ('R5', 7, 7)]:
            peer = RespondAfterFirst(peer_id, row, col, network)
            engine.register_robot(peer)
            network.register_robot(peer)
        defender.configure_defense(engine, network,
                                   ['R2', 'R3', 'R4', 'R5'], grid, TargetSensor(target))
        defender.start()
        self.run_engine(engine)
        self.assertEqual(defender.status, 'WAITING_FOR_QUORUM')
        self.assertEqual(defender.moves_completed, 1)
        self.assertEqual(defender.timeouts, 1)
        self.assertEqual(defender.get_position(), (3, 4))

    def test_silent_peers_eventually_stall_not_hang(self):
        defender, engine, _ = self.make_setup()
        defender.max_retries = 3
        defender.start()
        self.run_engine(engine)
        self.assertEqual(defender.status, 'STALLED')
        self.assertEqual(defender.moves_completed, 0)
        self.assertEqual(defender.timeouts, 3)
        self.assertEqual(defender.cancelled_requests, 3)
        self.assertIsNone(defender.request)
        self.assertFalse(engine.events)

    def test_physical_denial_does_not_crash_or_report_success(self):
        defender, engine, _ = self.make_setup(block_destination=True)
        defender.max_retries = 2
        defender.start()
        # Three distinct grants are enough for the existing Case D quorum.
        for i, sender in enumerate(['R2', 'R3', 'R4'], 1):
            defender.receive_message({
                'sender': sender, 'type': 'CELL_GRANT',
                'content': {'clock': i, 'number': defender.request['number']},
            })
        self.run_engine(engine)
        self.assertEqual(defender.status, 'STALLED')
        self.assertEqual(defender.moves_completed, 0)
        self.assertGreaterEqual(defender.move_denials, 1)
        self.assertFalse(engine.moving_robots)

    def test_late_grant_cannot_authorize_cancelled_request(self):
        defender, engine, _ = self.make_setup()
        defender.start()
        old = defender.request['number']
        defender.on_retry(defender.retry_generation)
        self.assertIsNotNone(defender.request)
        self.assertNotEqual(old, defender.request['number'])
        for i, sender in enumerate(['R2', 'R3', 'R4'], 1):
            defender.receive_message({
                'sender': sender, 'type': 'CELL_GRANT',
                'content': {'clock': i, 'number': old},
            })
        self.assertEqual(defender.status, 'REQUESTING')
        self.assertEqual(defender.moves_completed, 0)
        self.assertEqual(len(defender.waiting_for), 4)

    def test_successful_baseline_still_surrounds(self):
        with contextlib.redirect_stdout(io.StringIO()):
            honest, _, _, outcome = run_hardened_case_d()
        self.assertTrue(outcome['surrounded'])
        self.assertTrue(outcome['agreed'])
        self.assertTrue(all(robot.status == 'GUARDING' for robot in honest))
        self.assertTrue(all(robot.move_denials == 0 for robot in honest))

    def test_invalid_cancel_and_position_update_rejected(self):
        defender, _, _ = self.make_setup()
        defender.receive_message({'sender': 'R2', 'type': 'CELL_CANCEL',
                                  'content': {'clock': 1, 'number': 'bad'}})
        defender.receive_message({'sender': 'R3', 'type': 'POSITION_UPDATE',
                                  'content': {'clock': 2, 'cell': (999, 999)}})
        self.assertEqual(defender.rejected_messages, 2)


if __name__ == '__main__':
    unittest.main()
