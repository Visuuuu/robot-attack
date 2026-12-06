"""Consolidated scenarios.case_d implementation; protocol definitions retained from the course release."""


# ---- case_d ----
import random

from simulation.world import Grid
from simulation.world import Target
from simulation.world import TargetSensor
from simulation.engine import SimulationEngine
from simulation.messaging import AuthenticatedMessaging
from simulation.byzantine_legacy import CaseDDefender, ByzantineRobot


def run_case_d(seed=17, verbose=False):
    """Constrained 5-robot/1-Byzantine demonstration, NOT general Case D."""
    grid = Grid(7, 7)
    target = Target(4, 4)
    sensor = TargetSensor(target)
    engine = SimulationEngine()
    network = AuthenticatedMessaging(engine, 0.01)
    engine.set_environment(grid, target)
    engine.set_messaging(network)

    # Randomize which honest robot gets which starting position.
    # Positions are deliberately restricted to distance 2 from the target;
    # a general random-grid Case D explorer is still future work.
    starts = [(2, 4), (4, 6), (6, 4), (4, 2)]
    random.Random(seed).shuffle(starts)
    honest = []
    for i in range(4):
        r = CaseDDefender("R" + str(i + 1), starts[i][0], starts[i][1])
        honest.append(r)
        engine.register_robot(r)
        network.register_robot(r)

    malicious = ByzantineRobot("R5", 1, 1)
    engine.register_robot(malicious)
    network.register_robot(malicious)
    malicious.configure_attacker(network)

    all_ids = [r.robot_id for r in honest] + [malicious.robot_id]
    for r in honest:
        r.configure_defense(
            engine, network,
            [name for name in all_ids if name != r.robot_id],
            grid, sensor
        )

    # R5 lies differently to different receivers (equivocation).
    malicious.send_attack("R1", "TARGET_CLAIM", (1, 7))
    malicious.send_attack("R2", "TARGET_CLAIM", (7, 1))
    malicious.send_attack("R3", "TARGET_CLAIM", (1, 7))
    malicious.send_attack("R4", "TARGET_CLAIM", (7, 1))
    malicious.send_attack("R1", "START_POSITION", (7, 7))
    malicious.send_attack("R2", "START_POSITION", (2, 2))

    for r in honest:
        r.start()
    engine.run()
    defense_time = engine.current_time

    # Intrusion attempted AFTER guarded perimeter is established.
    # A malicious robot can move freely to unoccupied valid cells;
    # the simulator only enforces the physical single-occupancy rule.
    path = [(2, 1), (3, 1), (3, 2), (3, 3), (3, 4)]
    intrusion_blocked = False
    for cell in path:
        try:
            engine.request_move(malicious, cell[0], cell[1])
            engine.run()
        except ValueError:
            intrusion_blocked = True
            break

    guarded_cells = set(target.get_surrounding_positions(grid))
    defender_cells = set(r.get_position() for r in honest)
    surrounded = guarded_cells == defender_cells
    agreed = all(r.accepted_target == (4, 4) for r in honest)
    attacker_reached_neighbor = malicious.get_position() in guarded_cells
    outcome = {
        "surrounded": surrounded,
        "agreed": agreed,
        "intrusion_blocked": intrusion_blocked,
        "attacker_reached_neighbor": attacker_reached_neighbor,
        "defender_moves": sum(r.moves_completed for r in honest),
        "messages": sum(r.messages_sent for r in honest) + malicious.sent,
        "defense_time": defense_time,
        "time_after_attack": engine.current_time,
    }
    if verbose:
        print("CASE D - RESTRICTED BYZANTINE PROTOTYPE")
        for r in honest:
            print(r.robot_id, r.get_position(), r.status,
                  "accepted target:", r.accepted_target)
        print("Malicious:", malicious.get_position())
        for key in outcome:
            print(key + ":", outcome[key])
    return honest, malicious, engine, outcome


def cli_case_d():
    run_case_d(verbose=True)


# ---- case_d_hardened ----
# Case D experiment with untrusted input validation (restricted scenario).

from simulation.byzantine_legacy import ByzantineRobot
from simulation.byzantine_legacy import HardenedCaseDDefender


def run_hardened_case_d(seed=17, length=7, breadth=7, target_position=None):
    """Restricted authenticated Case D, configurable dimensions and interior target.

    Deliberately positions four benign robots one step away from the perimeter.
    This is not a general unknown-start exploration solution.
    """
    grid = Grid(length, breadth)
    if target_position is None:
        target_position = ((length + 1) // 2, (breadth + 1) // 2)
    tr, tc = target_position
    if not (3 <= tr <= length - 2 and 3 <= tc <= breadth - 2):
        raise ValueError("Restricted demonstration needs target >=2 cells from edges")
    target = Target(tr, tc)
    engine = SimulationEngine()
    network = AuthenticatedMessaging(engine, 0.01)
    engine.set_environment(grid, target)
    engine.set_messaging(network)
    sensor = TargetSensor(target)

    starts = [(tr - 2, tc), (tr, tc + 2), (tr + 2, tc), (tr, tc - 2)]
    random.Random(seed).shuffle(starts)

    honest = []
    for i in range(4):
        row, col = starts[i]
        robot = HardenedCaseDDefender("R" + str(i + 1), row, col)
        engine.register_robot(robot)
        network.register_robot(robot)
        honest.append(robot)

    attacker_start = next((cell for cell in ((r, c) for r in range(1, length + 1)
                                               for c in range(1, breadth + 1))
                           if cell not in starts and cell != target.get_position()), None)
    attacker = ByzantineRobot("R5", *attacker_start)
    engine.register_robot(attacker)
    network.register_robot(attacker)
    attacker.configure_attacker(network)

    ids = [robot.robot_id for robot in honest] + ["R5"]
    for robot in honest:
        peers = [name for name in ids if name != robot.robot_id]
        robot.configure_defense(engine, network, peers, grid, sensor)

    # Malicious equivocation and deliberately malformed reports.
    attacker.send_attack("R1", "TARGET_CLAIM", (1, 7))
    attacker.send_attack("R2", "TARGET_CLAIM", (7, 1))
    attacker.send_attack("R3", "TARGET_CLAIM", (1, 7))
    attacker.send_attack("R4", "TARGET_CLAIM", (7, 1))
    attacker.send_attack("R1", "TARGET_CLAIM", (999, 999))
    network.send_message(attacker, "R2", "TARGET_CLAIM", {"position": "bad", "clock": 8})
    network.send_message(attacker, "R3", "CELL_GRANT", {"number": "bad", "clock": 9})
    network.send_message(attacker, "R4", "UNRECOGNIZED", {"clock": 10})

    for robot in honest:
        robot.start()
    engine.run()

    expected = set(target.get_surrounding_positions(grid))
    actual = set(robot.get_position() for robot in honest)
    outcome = {
        "surrounded": actual == expected,
        "agreed": all(robot.accepted_target == (tr, tc) for robot in honest),
        "invalid_messages_rejected": sum(robot.rejected_messages for robot in honest),
        "equivocations_detected": sum(robot.equivocations for robot in honest),
        "defense_time": engine.current_time,
        "messages_sent_by_defenders": sum(robot.messages_sent for robot in honest),
        "moves_completed": sum(robot.moves_completed for robot in honest),
        "timeouts": sum(robot.timeouts for robot in honest),
        "move_denials": sum(robot.move_denials for robot in honest),
        "conflicting_grants_deferred": sum(robot.conflicting_grants_deferred for robot in honest),
        "stalled_robots": sum(robot.status == "STALLED" for robot in honest),
    }
    return honest, attacker, engine, outcome


def cli_case_d_hardened():
    honest, attacker, engine, outcome = run_hardened_case_d()
    print("CASE D — HARDENED MESSAGE VALIDATION")
    for key in outcome:
        print(key + ":", outcome[key])


# ---- case_d_certified ----
# Certified restricted Case D experiment: no central robot coordination.
from simulation.messaging import AuthenticatedFaultMessaging
from simulation.byzantine_legacy import CertifiedCaseDDefender


def run_certified_case_d(seed=17, length=7, breadth=7, target_position=None, faults=None):
    grid = Grid(length, breadth)
    if target_position is None:
        target_position = ((length + 1) // 2, (breadth + 1) // 2)
    tr, tc = target_position
    if not (3 <= tr <= length - 2 and 3 <= tc <= breadth - 2):
        raise ValueError("Restricted scenario requires an interior target with margin")
    target = Target(tr, tc)
    engine = SimulationEngine()
    network = AuthenticatedFaultMessaging(engine, 0.01) if faults else AuthenticatedMessaging(engine, 0.01)
    if faults:
        network.duplicate_types.update(faults.get("duplicate_types", ()))
        network.drop_types.update(faults.get("drop_types", ()))
        network.extra_delays.update(faults.get("extra_delays", {}))
    engine.set_environment(grid, target)
    engine.set_messaging(network)
    sensor = TargetSensor(target)
    starts = [(tr-2,tc), (tr,tc+2), (tr+2,tc), (tr,tc-2)]
    random.Random(seed).shuffle(starts)
    honest = []
    for i, (r,c) in enumerate(starts, start=1):
        robot = CertifiedCaseDDefender(f"R{i}", r, c)
        engine.register_robot(robot)
        network.register_robot(robot)
        honest.append(robot)
    attacker_start = next((p for p in ((r,c) for r in range(1,length+1)
        for c in range(1,breadth+1)) if p not in starts and p != (tr,tc)))
    attacker = ByzantineRobot("R5", *attacker_start)
    engine.register_robot(attacker)
    network.register_robot(attacker)
    attacker.configure_attacker(network)
    names = [r.robot_id for r in honest] + ["R5"]
    for robot in honest:
        robot.configure_defense(engine, network, [n for n in names if n != robot.robot_id], grid, sensor)
    if faults:
        for identity in faults.get("crashed", ()):
            network.crash(identity)
    # Byzantine tries fake target claims and voting for a bogus location.
    for receiver in [r.robot_id for r in honest]:
        attacker.send_attack(receiver, "TARGET_CLAIM", (1,1))
        for kind in ("BFT_PREPARE", "BFT_COMMIT"):
            network.send_message(attacker, receiver, kind,
                {"clock": 11, "topic": "target", "epoch": 0, "value": (1,1)})
    for robot in honest:
        robot.start()
    engine.run()
    expected = set(target.get_surrounding_positions(grid))
    results = {
        "surrounded": {r.get_position() for r in honest} == expected,
        "agreement": all(r.accepted_target == (tr,tc) for r in honest),
        "certified": all(r.certified_target is not None for r in honest),
        "quorum": len(honest[0].target_ballot.decision_certificate or ()),
        "consistent_certificates": len({r.certified_target[0] for r in honest if r.certified_target}) <= 1,
        "move_denials": sum(r.move_denials for r in honest),
        "stalled": sum(r.status == "STALLED" for r in honest),
        "time": engine.current_time,
        "messages": sum(r.messages_sent for r in honest),
        "scope": "restricted 5 robots, one Byzantine, guarded starts, eventual delivery",
    }
    return honest, attacker, engine, results


def cli_case_d_certified():
    robots, attacker, engine, results = run_certified_case_d()
    print("CASE D CERTIFIED EXPERIMENT")
    for key, value in results.items():
        print(f"{key}: {value}")


# ---- case_d_integrated ----
# End-to-end Case D runner. The scenario builder/observer never chooses routes.
import argparse, contextlib, io, json, random
from simulation.byzantine import IntegratedDefender
from simulation.byzantine import CourseDefender


class BoundedLossNetwork(AuthenticatedFaultMessaging):
    """Fault injector: drops the first copy of each selected logical message."""
    def __init__(self,engine):
        super().__init__(engine,0.01)
        self.first_copy = set()
        self.transient_loss = False

    def send_message(self,sender,receiver_id,message_type,content):
        robot_id = getattr(sender,'robot_id',None)
        if robot_id is None or self.robots.get(robot_id) is not sender:
            raise PermissionError('Sender identity not authenticated')
        if self.transient_loss and isinstance(sender, IntegratedDefender) and message_type in sender.RELIABLE_TYPES:
            payload = {k:v for k,v in content.items() if k!='clock'}
            key = (robot_id,receiver_id,message_type,repr(sorted(payload.items())))
            if key not in self.first_copy:
                self.first_copy.add(key); self.dropped += 1; return
        super().send_message(sender,receiver_id,message_type,content)


class AuditedEngine(SimulationEngine):
    """Passive pre-physical-check audit; never authorizes a robot's decision."""
    def __init__(self):
        super().__init__()
        self.live = {}
        self.authorization_conflicts = 0
        self.invalid_certificates = 0
        self.authorizations = 0
        self.attacker_guard_denials = 0

    def register_robot(self, robot):
        super().register_robot(robot)
        if isinstance(robot, IntegratedDefender):
            self.live[robot.get_position()] = robot.robot_id

    def request_move(self, robot, row, col):
        cell = (row,col)
        if isinstance(robot,IntegratedDefender):
            self.authorizations += 1
            valid = (robot.active is not None and robot.active[1] == cell
                     and len(robot.grants) >= robot.quorum
                     and robot.grants.issubset(set(robot.peers)|{robot.robot_id}))
            if valid:
                for name in robot.grants:
                    voter = self.messaging.robots[name]
                    if isinstance(voter, IntegratedDefender) and voter.voter.locks.get(cell) != (robot.robot_id,robot.active[0]):
                        valid = False
            if not valid:
                self.invalid_certificates += 1
            if cell in self.live and self.live[cell] != robot.robot_id:
                self.authorization_conflicts += 1
        try:
            super().request_move(robot,row,col)
        except ValueError:
            # Passive observation only; do not disclose target coordinates to attackers.
            if isinstance(robot, MobileByzantineRobot) and cell in self.grid.get_neighbors(*self.target.get_position()):
                self.attacker_guard_denials += 1
            raise
        if isinstance(robot, IntegratedDefender):
            self.live[cell] = robot.robot_id

    def complete_movement(self, data):
        if isinstance(data['robot'],IntegratedDefender):
            self.live.pop(data['from'],None)
        super().complete_movement(data)


class MobileByzantineRobot(ByzantineRobot):
    """Bounded local exploration; the attacker ignores benign cell voting.

    The physical engine still enforces exclusive occupancy. No global target or
    occupancy map is read: failed move requests are local obstacle feedback.
    An attacker that senses the target holds its current guard cell.
    """
    def configure_search(self, engine, grid, sensor, peers):
        self.engine, self.grid, self.sensor = engine, grid, sensor
        self.peers = peers
        self.visited = {self.get_position()}
        self.blocked_attempts = 0
        self.attempts = 0
        self.discovered = False
        self.status = 'SEARCHING'
        self.max_attempts = 2 * grid.length * grid.breadth

    def start_search(self):
        self.step_search()

    def step_search(self):
        if self.sensor.scan(self) is not None:
            self.discovered = True
            self.status = 'GUARD_COMPROMISED'
            return
        if self.attempts >= self.max_attempts:
            self.status = 'SEARCH_EXHAUSTED'
            return
        # BFS through locally known free routes, prioritizing unvisited cells.
        from collections import deque
        start = self.get_position()
        blocked = set()
        while self.attempts < self.max_attempts:
            queue = deque([(start, None)])
            seen = {start}
            choice = None
            while queue:
                cell, first = queue.popleft()
                if first is not None and cell not in self.visited:
                    choice = first
                    break
                for nxt in sorted(self.grid.get_neighbors(*cell)):
                    if nxt not in seen and nxt not in blocked:
                        seen.add(nxt)
                        queue.append((nxt, nxt if first is None else first))
            if choice is None:
                self.status = 'SEARCH_BLOCKED' if blocked else 'SEARCH_EXHAUSTED'
                return
            self.attempts += 1
            try:
                self.engine.request_move(self, *choice)
                self.status = 'MOVING'
                return
            except ValueError:
                self.blocked_attempts += 1
                blocked.add(choice)
        self.status = 'SEARCH_EXHAUSTED'

    def complete_move(self, row, col):
        super().complete_move(row, col)
        self.visited.add(self.get_position())
        self.status = 'SEARCHING'
        # Honest location announcements are optional attacker behavior, not
        # trusted truth or a grant. This model sends them to reduce stale paths.
        for peer in self.peers:
            self.messaging.send_message(self, peer, 'D_POSITION', {
                'seq': self.moves_completed, 'cell': self.get_position(),
                'clock': self.moves_completed + 10})
        self.step_search()


def run_integrated_case_d(seed=17,length=7,breadth=7,k=5,f=1,layout='near',fault='baseline',target_position=None,starts=None):
    mobile = fault in ('mobile', 'mobile_over_budget')
    over_budget = fault == 'mobile_over_budget'
    actual_faults = f
    if type(k) is not int or type(f) is not int or f<1:
        raise ValueError('Require positive integer robot and fault counts')
    if over_budget:
        if f < 4 or k-f < 4 or f <= (k-1)//3:
            raise ValueError('Over-budget experiment requires at least four attackers and four defenders')
        f = (k-1)//3  # honest configured fault bound, not actual adversary count
    elif k<3*f+1:
        raise ValueError('Require f>=1 and k>=3f+1')
    if k-actual_faults<4:
        raise ValueError('Interior target needs four benign robots')
    grid=Grid(length,breadth)
    target_position=target_position or ((length+1)//2,(breadth+1)//2)
    tr,tc=target_position
    if not (2<=tr<length and 2<=tc<breadth) or k>=length*breadth:
        raise ValueError('Require an interior target and enough free cells')
    target=Target(tr,tc)
    rng=random.Random(seed)
    pool=[(r,c) for r in range(1,length+1) for c in range(1,breadth+1) if (r,c)!=target_position]
    rng.shuffle(pool)
    if starts is None:
        if layout=='random':
            starts=pool[:k]
        elif layout=='near':
            # Favorable but not preassigned positions; use varied distances and shuffled identities.
            near=[p for p in [(tr-1,tc),(tr,tc+2),(tr+2,tc),(tr,tc-2)] if p in pool]
            rng.shuffle(near)
            diagonal=(tr-1,tc-1)
            extras=[p for p in pool if p not in near and p not in grid.get_neighbors(tr,tc) and p!=diagonal]
            # One attacker within a single step of two guard cells, so the
            # post-perimeter physical attack is actually exercised.
            starts=(near+extras[:k-actual_faults-len(near)]+[diagonal]+extras[k-actual_faults-len(near):k-len(near)-1])[:k]
        else: raise ValueError('Unknown layout')
    starts=[tuple(p) for p in starts]
    if len(starts)!=k or len(set(starts))!=k or any(p not in pool for p in starts):
        raise ValueError('Invalid distinct starting positions')
    engine=AuditedEngine(); engine.set_environment(grid,target)
    network=BoundedLossNetwork(engine); engine.set_messaging(network)
    if fault=='duplicate': network.duplicate_types.update(('D_START','D_CLAIM','D_PREPARE','D_COMMIT','D_REQUEST','D_GRANT','D_RELEASE','D_POSITION'))
    elif fault=='delay': network.extra_delays.update({'D_START':0.05,'D_CLAIM':0.09,'D_PREPARE':0.11,'D_COMMIT':0.03,'D_GRANT':0.07,'D_RELEASE':0.09,'D_POSITION':0.01})
    elif fault in ('transient_loss','course_loss'): network.transient_loss=True
    elif fault=='loss': network.drop_types.add('D_GRANT') # permanent loss, negative liveness test
    elif fault not in ('baseline','silent','early','crash','within_budget_crash','contention','course','course_restart','mobile','mobile_over_budget'): raise ValueError('Unknown fault scenario')
    sensor=TargetSensor(target)
    # In the within-budget scenario, one faulty identity crashes instead of
    # behaving Byzantine; it has announced its initial physical occupancy.
    # Swap that robot to a non-guard start away from the primary approach.
    benign_count=k-actual_faults+(fault=='within_budget_crash')
    robot_class = CourseDefender if fault in ('course','course_loss','course_restart') else IntegratedDefender
    defenders=[robot_class(f'R{i+1}',*p,f) for i,p in enumerate(starts[:benign_count])]
    attacker_class = MobileByzantineRobot if mobile else ByzantineRobot
    attackers=[attacker_class(f'R{i+1}',*p) for i,p in enumerate(starts[benign_count:],start=benign_count)]
    all_robots=defenders+attackers
    for robot in all_robots:
        engine.register_robot(robot); network.register_robot(robot)
    names=[r.robot_id for r in all_robots]
    for r in defenders: r.setup(engine,network,[n for n in names if n!=r.robot_id],grid,sensor)
    for a in attackers:
        a.configure_attacker(network)
        if mobile: a.configure_search(engine,grid,sensor,[n for n in names if n!=a.robot_id])
        if fault=='silent': network.crash(a.robot_id); continue
        # Byzantine lies and equivocation: no honest target validity assumption is made about attackers.
        for j,r in enumerate(defenders):
            false=(1,1) if j%2==0 else (length,breadth)
            network.send_message(a,r.robot_id,'D_CLAIM',{'cell':false,'clock':1})
            network.send_message(a,r.robot_id,'D_PREPARE',{'topic':'target','epoch':0,'value':false,'clock':2})
            network.send_message(a,r.robot_id,'D_COMMIT',{'topic':'target','epoch':0,'value':false,'clock':3})
            # False conflicting assignment proposal, deliberately not enough for a quorum.
            network.send_message(a,r.robot_id,'D_PREPARE',{'topic':'assignment','epoch':0,'value':((a.robot_id,1,1),),'clock':4})
    if fault=='course_restart':
        # One safe-boundary crash; no movement during downtime.
        defenders[0].restart_enabled=True
    for r in defenders: r.start()
    # Crash after sending initial occupancy announcements, before the start timer.
    # Combined with f Byzantine robots this exceeds the configured fault budget.
    if fault in ('crash','within_budget_crash'): network.crash(defenders[-1].robot_id); defenders[-1].status='CRASHED'
    # Negative early-intrusion test: an attacker can physically take an open guard cell.
    early=False
    guards=set(grid.get_neighbors(tr,tc))
    if fault=='early':
        for a in attackers:
            if a.get_position() in guards: early=True; continue
            choices=guards.intersection(grid.get_neighbors(*a.get_position()))
            for cell in sorted(choices):
                try: engine.request_move(a,*cell); early=True; break
                except ValueError: pass
    if mobile:
        for a in attackers: a.start_search()
    if fault=='contention':
        # A Byzantine may request locks but must not gain multiple identities.
        # Delayed stale requests after a release are rejected by each voter.
        for a in attackers:
            for r in defenders:
                network.send_message(a,r.robot_id,'D_RELEASE',{'number':99,'cell':(1,1),'clock':8})
                network.send_message(a,r.robot_id,'D_REQUEST',{'number':99,'cell':(1,1),'clock':9,'stamp':8})
    # Mobile experiment: the observer latches the first physical breach,
    # but does not notify robots or stop until the perimeter is fully occupied.
    # Only completed robot positions count (not in-flight reservations).
    first_breach = None
    termination = None
    def agreement_state():
        alive = [r for r in defenders if r.status != 'CRASHED']
        plans = [r.plan_ballot.decision for r in alive]
        agreed = bool(plans) and all(p is not None and p == plans[0] for p in plans)
        certified = agreed and all(r.target_position == target_position for r in alive)
        positions = {r.robot_id: r.get_position() for r in alive}
        matched = certified and all(positions.get(name) == (row, col) for name, row, col in plans[0])
        return certified, matched

    def observe_endpoint():
        nonlocal first_breach, termination
        occupied_bad = guards.intersection(a.get_position() for a in attackers)
        occupied_all = guards.intersection(r.get_position() for r in all_robots)
        if occupied_bad and first_breach is None:
            first_breach = engine.current_time
        if occupied_all != guards:
            return False
        if first_breach is not None:
            termination = 'FULL_TAKEOVER' if occupied_bad == guards else 'PERIMETER_COMPROMISED'
            return True
        certified, matched = agreement_state()
        if certified and matched:
            termination = 'DEFENSE_SUCCESS' if not (engine.authorization_conflicts or engine.invalid_certificates) else 'SAFETY_FAILED'
            return True
        return False

    if mobile:
        engine.stop_when = observe_endpoint
    engine.run()
    alive=[r for r in defenders if r.status!='CRASHED']
    plans=[r.plan_ballot.decision for r in alive]
    agreed=bool(plans) and all(p is not None and p==plans[0] for p in plans)
    certified=all(r.target_position==target_position for r in alive) and agreed
    covered=guards.issubset({r.get_position() for r in alive})
    intruded=(first_breach is not None) if mobile else (early or any(a.get_position() in guards for a in attackers))
    # After completion, physically attempt one neighbor step if available.
    blocked=0
    if covered and not mobile:
        for a in attackers:
            for cell in sorted(guards.intersection(grid.get_neighbors(*a.get_position()))):
                try: engine.request_move(a,*cell); intruded=True
                except ValueError: blocked+=1
    if engine.events and not mobile: engine.run()
    safety=engine.authorization_conflicts==0 and engine.invalid_certificates==0
    success=certified and covered and safety and not intruded
    if mobile:
        success = success and termination == "DEFENSE_SUCCESS"
    result={'success':success,'status':'CONDITIONAL_PASS' if success else 'INCOMPLETE',
        'seed':seed,'grid':f'{length}x{breadth}','k':k,'f':f,'actual_byzantine':len(attackers),'crashed':sum(r.status=='CRASHED' for r in defenders),'layout':layout,'fault':fault,
        'surrounded':covered,'agreed':agreed,'certified':certified,'intrusion_blocked':covered and not intruded and blocked>0,
        'attacker_reached_neighbor':intruded,'post_defense_attempts_blocked':blocked,
        'protocol_safety':safety,'authorization_conflicts':engine.authorization_conflicts,
        'invalid_certificates':engine.invalid_certificates,'authorizations':engine.authorizations,
        'post_commit_moves':sum(r.post_commit_moves for r in defenders),
        'moves':sum(r.moves_completed for r in defenders),'time':round(engine.current_time,4),
        'messages':sum(r.messages_sent for r in defenders),'move_denials':sum(r.move_denials for r in defenders),
        'timeouts':sum(r.timeouts for r in defenders),'replans':sum(r.replans for r in defenders),
        'yield_requests':sum(r.yield_requests for r in defenders),'yield_moves':sum(r.yield_moves for r in defenders),'resends':sum(r.resends for r in defenders),
        'stalled':sum(r.status=='STALLED' for r in defenders),'quorum':k-f,
        'dropped':network.dropped,'duplicated':network.duplicated,
        'view_changes':sum(getattr(r,'view_changes',0) for r in defenders),
        'acks':sum(getattr(r,'acks',0) for r in defenders),
        'checkpoint_restarts':sum(getattr(r,'restarts',0) for r in defenders),
        'cycles_seen':sum(getattr(r,'cycles_seen',0) for r in defenders),
        'cycle_yields':sum(getattr(r,'cycle_yields',0) for r in defenders),
        'exhausted_packets':sum(getattr(r,'exhausted_packets',0) for r in defenders),
        'positions':{r.robot_id:r.get_position() for r in all_robots},
        'statuses':{r.robot_id:r.status for r in all_robots},
        'note':'Fixed membership; bounded reliable startup; authenticated simulation; conditional liveness; no full PBFT or universal early defense.'}
    if mobile:
        occupied = guards.intersection(a.get_position() for a in attackers)
        full = occupied == guards
        result.update(attacker_moves=sum(a.moves_completed for a in attackers),
            attacker_move_denials=sum(a.blocked_attempts for a in attackers),
            attacker_guard_denials=engine.attacker_guard_denials,
            intrusion_blocked=covered and not intruded and engine.attacker_guard_denials>0,
            attacker_guard_cells=len(occupied), full_takeover=full,
            fault_bound_exceeded=over_budget,
            first_breach_time=None if first_breach is None else round(first_breach,4),
            benign_guard_cells=len(guards.intersection(r.get_position() for r in alive)),
            occupied_guard_cells=len(guards.intersection(r.get_position() for r in all_robots)),
            termination_reason=termination or 'EVENT_QUEUE_EXHAUSTED',
            unprocessed_events=len(engine.events),
            status='FULL_TAKEOVER' if full else 'TARGET_COMPROMISED' if intruded else 'DEFENSE_SUCCESS' if success else 'DEFENSE_INCOMPLETE',
            note='Mobile attackers explore using local sensing and physical move feedback; no guaranteed defense for arbitrary starts. Over-budget runs are outside the Byzantine fault guarantee.' if over_budget else 'Mobile attackers explore using local sensing and physical move feedback. Conditional defense only; no universal early-intrusion guarantee.')
    return defenders,attackers,engine,result


def cli_case_d_integrated():
    p=argparse.ArgumentParser(); p.add_argument('--seed',type=int,default=17); p.add_argument('--rows',type=int,default=7); p.add_argument('--cols',type=int,default=7)
    p.add_argument('--robots',type=int,default=5); p.add_argument('--malicious',type=int,default=1); p.add_argument('--layout',choices=['near','random'],default='near')
    p.add_argument('--fault',choices=['baseline','silent','duplicate','delay','transient_loss','loss','early','crash','within_budget_crash','contention','course','course_loss','course_restart','mobile','mobile_over_budget'],default='baseline'); a=p.parse_args()
    with contextlib.redirect_stdout(io.StringIO()):
        _,_,_,out=run_integrated_case_d(a.seed,a.rows,a.cols,a.robots,a.malicious,a.layout,a.fault)
    print(json.dumps(out,indent=2))


if __name__ == '__main__':
    cli_case_d_integrated()
