"""Execute an existing simulation and capture its real engine events.

The tracing hooks observe the simulator; they never choose robot actions.
Hooks are temporarily installed under a lock to avoid cross-request contamination.
"""

import contextlib
import io
import threading
from unittest.mock import patch

from run_cases import execute
from case_d_integrated import run_integrated_case_d
from case_abc_configurable import run_configurable_case
from simulation.case_d_robot import ByzantineRobot
from simulation.engine import SimulationEngine

_RUN_LOCK = threading.Lock()
_MAX_RECORDED_EVENTS = 20000


def _json_safe(value):
    """Convert event payloads to JSON-compatible values without robot objects."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (tuple, list)):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items() if k != 'robot'}
    return str(value)


def _snapshot(robot):
    return {
        'id': robot.robot_id,
        'position': list(robot.get_position()),
        'status': robot.status,
        'malicious': isinstance(robot, ByzantineRobot),
    }


def simulate(case, seed=17, **advanced):
    """Return one complete, deterministic playback, including failures.

    A trace item represents a processed engine event, not a fabricated animation.
    `move_completed` events describe committed positions (not speculative moves).
    """
    case = case.upper()
    if case not in ('A', 'B', 'C', 'D', 'D2'):
        raise ValueError('Case must be A, B, C, D, or D2')
    if not isinstance(seed, int) or not 0 <= seed <= 100000:
        raise ValueError('seed must be an integer from 0 to 100000')

    configurable = advanced.pop("configurable", False)
    initial = []
    timeline = []
    event_count = 0
    active_engine = None
    original_register = SimulationEngine.register_robot
    original_process = SimulationEngine.process_next_event

    def register_hook(engine, robot):
        nonlocal active_engine
        original_register(engine, robot)
        active_engine = engine
        initial.append(_snapshot(robot))

    def process_hook(engine):
        nonlocal event_count
        event = original_process(engine)
        if event is None:
            return None
        event_count += 1
        if len(timeline) >= _MAX_RECORDED_EVENTS:
            return event
        moment, _, kind, payload = event
        item = {'index': event_count, 'time': round(moment, 5)}
        if kind == 'MESSAGE_DELIVERY':
            item.update({
                'type': 'message', 'sender': payload['sender'],
                'receiver': payload['receiver'], 'message_type': payload['type'],
                'content': _json_safe(payload.get('content', {})),
            })
        elif kind == 'MOVE_COMPLETED':
            item.update({
                'type': 'move_completed', 'robot_id': payload['robot'].robot_id,
                'from': list(payload['from']), 'to': list(payload['to']),
            })
        else:
            item.update({'type': 'engine_event', 'event_type': kind})
        timeline.append(item)
        return event

    with _RUN_LOCK:
        # The old demonstrations may print diagnostics. Keep HTTP responses clean.
        with patch.object(SimulationEngine, 'register_robot', register_hook), \
                patch.object(SimulationEngine, 'process_next_event', process_hook), \
                contextlib.redirect_stdout(io.StringIO()):
            try:
                if case == 'D2':
                    data = run_integrated_case_d(seed=seed, **advanced)
                elif configurable and case in 'ABC':
                    data = run_configurable_case(case,seed=seed,**advanced)
                else:
                    data = execute(case,seed)
                run_error = None
            except Exception as exc:
                data = None
                run_error = f'{type(exc).__name__}: {exc}'

    if active_engine is None:
        raise RuntimeError('Simulation did not initialize its engine')
    grid = active_engine.grid
    target = active_engine.target
    required = set(target.get_surrounding_positions(grid))
    final_robots = list(active_engine.messaging.robots.values())
    final = [_snapshot(robot) for robot in final_robots]
    benign = [robot for robot in final_robots if not isinstance(robot, ByzantineRobot) and robot.status != 'CRASHED']
    positions = {robot.get_position() for robot in benign}
    surrounded = required.issubset(positions)

    # Case D's demonstration contains a post-perimeter attack. Report this
    # explicitly; don't confuse it with general Byzantine safety.
    if configurable and case in 'ABC' and data is not None:
        metrics = dict(data[-1])
        success = metrics['success']
        status = metrics['status']
        note = 'Configurable shared coordination protocol; baseline remains available.'
    elif case == 'D2' and data is not None:
        _, _, _, outcome = data
        metrics = dict(outcome)
        success = outcome['success']
        status = outcome['status']
        note = outcome['note']
    elif case == 'D' and data is not None:
        _, _, _, outcome = data
        metrics = dict(outcome)
        success = bool(outcome['surrounded'] and outcome['agreed']
                       and outcome['intrusion_blocked']
                       and not outcome['attacker_reached_neighbor'])
        status = 'RESTRICTED_PASS' if success else 'FAILED'
        note = ('Fixed 7x7 scenario; attack occurs after perimeter formation. '
                'This does not establish early-intrusion prevention or full Byzantine safety.')
    else:
        metrics = {
            'time': round(active_engine.current_time, 4),
            'moves': sum(getattr(robot, 'moves_completed', 0) for robot in benign),
            'messages': sum(getattr(robot, 'messages_sent', 0) for robot in benign),
            'pending_events': len(active_engine.events),
        }
        success = surrounded and run_error is None
        status = 'PASS' if success else ('ERROR' if run_error else 'INCOMPLETE')
        note = ('Fixed demonstration configuration.' if case in ('A', 'B')
                else 'Seeded random initial positions; success is seed-specific.'
                if case == 'C' else 'Simulation raised an error; see error field.')

    if run_error is not None:
        success = False
        status = 'ERROR'

    return {
        'case': case,
        'seed': seed if case in ('C', 'D', 'D2') else None,
        'grid': {'rows': grid.length, 'cols': grid.breadth},
        'target': list(target.get_position()),
        'surrounding_cells': [list(cell) for cell in sorted(required)],
        'initial_robots': initial,
        'final_robots': final,
        'timeline': timeline,
        'events_processed': event_count,
        'events_truncated': event_count > len(timeline),
        'success': success,
        'surrounded': surrounded,
        'status': status,
        'metrics': metrics,
        'note': note,
        'error': run_error,
    }
