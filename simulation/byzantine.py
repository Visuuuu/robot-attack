"""Consolidated simulation.byzantine implementation; protocol definitions retained from the course release."""


# ---- case_d_integrated ----
# Integrated fixed-membership Case D: certified goals and quorum cell ownership.
# 
# Assumptions: authenticated endpoints, bounded reliable startup announcements,
# correct local adjacency sensors, at most f faulty identities, n >= 3f+1.
# Agreement safety is per immutable epoch; there is no view change. A malicious
# participant can obstruct progress, but cannot forge a benign vote or release.
from collections import defaultdict, deque
from simulation.robot import ReservationRobot
from simulation.agreement import CertifiedVoteState
from simulation.world import calculate_assignment


class CellVoter:
    """Per-robot lock table. Retired numbers cannot be resurrected by replay."""
    def __init__(self):
        self.starts = defaultdict(set)
        self.locks = {}
        self.retired = set()
        self.request_cells = {}

    def register_start(self, owner, cell):
        if (owner, 0) not in self.retired:
            self.starts[cell].add(owner)

    def grant(self, owner, number, cell):
        key = (owner, number)
        if key in self.retired or number <= 0:
            return False
        if self.request_cells.setdefault(key, cell) != cell:
            return False
        if self.starts.get(cell) or self.locks.get(cell, key) != key:
            return False
        self.locks[cell] = key
        return True

    def release(self, owner, number, cell):
        key = (owner, number)
        if number == 0:
            self.starts[cell].discard(owner)
        elif self.request_cells.get(key, cell) != cell:
            return
        elif self.locks.get(cell) == key:
            del self.locks[cell]
        self.retired.add(key)


class IntegratedDefender(ReservationRobot):
    START_WINDOW = 0.30
    RESEND_DELAY = 0.08
    RELIABLE_TYPES = {"D_START", "D_READY", "D_CLAIM", "D_PREPARE", "D_COMMIT", "D_REQUEST", "D_GRANT", "D_RELEASE", "D_POSITION", "D_YIELD"}
    MAX_FAILURES = 35
    MAX_MOVES = 100
    MAX_REQUESTS = 180
    MAX_REPLANS = 180

    def __init__(self, robot_id, row, col, f):
        super().__init__(robot_id, row, col)
        self.f = f
        self.voter = CellVoter()
        self.initial_positions = {robot_id: self.get_position()}
        self.positions = {robot_id: (0, self.get_position())}
        self.voter.register_start(robot_id, self.get_position())
        self.held = (0, self.get_position())
        self.active = None
        self.grants = set()
        self.target_ballot = self.plan_ballot = None
        self.claims = {}
        self.target_position = None
        self.plan = None
        self.started = False
        self.timer_generation = 0
        self.failure_streak = 0
        self.timeouts = 0
        self.move_denials = 0
        self.replans = 0
        self.conflicts_deferred = 0
        self.rejected = 0
        self.post_commit_moves = 0
        self.visited = {self.get_position()}
        self.avoid = set()
        self.wait_for = set()
        self.position_seq = 0
        self.sensed = False
        self.frozen_starts = None
        self.ready = {robot_id}
        self.status = 'STARTUP'
        self.yield_cell = None
        self.yield_requests = 0
        self.yield_moves = 0
        self.resends = 0

    def setup(self, engine, network, peers, grid, sensor):
        self.configure(engine, network, peers)
        self.grid, self.sensor = grid, sensor
        members = [self.robot_id, *peers]
        self.target_ballot = CertifiedVoteState(self.robot_id, members, self.f)
        self.plan_ballot = CertifiedVoteState(self.robot_id, members, self.f, 'assignment')
        self.quorum = len(members) - self.f

    def send(self, receiver, message_type, content):
        # One bounded sender-local retransmission. All receiving handlers are
        # idempotent or bind to a request number; no global delivery oracle.
        super().send(receiver, message_type, content)
        if message_type in self.RELIABLE_TYPES:
            self.engine.schedule_event(self.RESEND_DELAY, 'MESSAGE_DELIVERY', {
                'sender':self.robot_id,'receiver':self.robot_id,'type':'D_RESEND',
                'content':{'receiver':receiver,'kind':message_type,'payload':content.copy()}})

    def later(self, delay, action):
        self.timer_generation += 1
        self.engine.schedule_event(delay, 'MESSAGE_DELIVERY', {
            'sender': self.robot_id, 'receiver': self.robot_id, 'type': 'D_LOCAL_TIMER',
            'content': {'generation': self.timer_generation, 'action': action}})

    def start(self):
        self.broadcast('D_START', {'cell': self.get_position()})
        self.later(self.START_WINDOW, 'startup')

    def valid_cell(self, v):
        return (isinstance(v, (tuple,list)) and len(v) == 2 and
                all(type(x) is int for x in v) and self.grid.is_valid_position(*v))

    def cast(self, ballot, phase, value):
        if ballot.local_vote(phase, value):
            self.broadcast('D_'+phase, {'topic': ballot.topic, 'epoch': 0, 'value': value})

    def advance(self):
        if not self.started:
            return
        for ballot in (self.target_ballot, self.plan_ballot):
            if ballot.local_prepare is not None and ballot.local_commit is None and ballot.has_quorum(ballot.prepared, ballot.local_prepare):
                self.cast(ballot, 'COMMIT', ballot.local_prepare)
        if self.target_ballot.decision is not None and self.target_position is None:
            self.target_position = self.target_ballot.decision
            # Same authenticated start snapshot => same deterministic assignment.
            # A malicious plausible start claim can cause a bad plan or disagreement;
            # no claim of general Byzantine liveness is made.
            if len(self.frozen_starts) >= len(self.grid.get_neighbors(*self.target_position)):
                mapping = calculate_assignment(self.frozen_starts, self.target_position, self.grid)
                plan = tuple(sorted((name,*cell) for name,cell in mapping.items()))
                self.cast(self.plan_ballot, 'PREPARE', plan)
        if self.plan_ballot.decision is not None and self.plan is None:
            self.plan = {name:(r,c) for name,r,c in self.plan_ballot.decision}
            self.assignment_map = self.plan.copy()
            self.assigned_position = self.plan.get(self.robot_id)
            # An already moving exploration step cannot be revoked.
            if self.status != 'MOVING':
                self.cancel_active()
                self.later(0.01, 'step')

    def observe(self):
        found = self.sensor.scan(self)
        if found is not None and not self.sensed:
            self.sensed = True
            self.claims[self.robot_id] = found
            self.broadcast('D_CLAIM', {'cell': found})
        self.try_target()

    def try_target(self):
        if self.started and self.target_ballot.local_prepare is None:
            for value in sorted(set(self.claims.values())):
                if sum(v == value for v in self.claims.values()) >= self.f+1:
                    self.cast(self.target_ballot, 'PREPARE', value)
                    break
        self.advance()

    def path(self, goals, blocked):
        start = self.get_position()
        queue = deque([(start, None)])
        seen = {start}
        while queue:
            cell, first = queue.popleft()
            if cell in goals and first is not None:
                return first
            for nxt in sorted(self.grid.get_neighbors(*cell)):
                if nxt not in seen and nxt not in blocked:
                    seen.add(nxt)
                    queue.append((nxt, nxt if first is None else first))
        return None

    def choose_cell(self):
        blocked = {p for name,(_,p) in self.positions.items() if name != self.robot_id}
        blocked |= self.avoid
        # Claims are hints only; do not let a single false report masquerade as a decision.
        if self.sensed:
            blocked.add(self.claims[self.robot_id])
        blocked |= {v for v in self.claims.values() if sum(x == v for x in self.claims.values()) >= self.f+1}
        if self.target_position:
            blocked.add(self.target_position)
        if self.yield_cell is not None:
            if self.yield_cell in blocked:
                self.yield_cell = None
            else:
                return self.path({self.yield_cell}, blocked)
        if self.plan is not None:
            if self.assigned_position is None or self.get_position() == self.assigned_position:
                self.status = 'COMPLETED'
                return None
            # Avoid final guards whenever possible; they do not need to yield.
            nxt = self.path({self.assigned_position}, blocked)
            if nxt is None:
                for name,(_,p) in self.positions.items():
                    if name != self.robot_id and p == self.assigned_position:
                        self.send(name,'D_YIELD',{'cell':p})
                        self.yield_requests += 1
            return nxt
        if self.target_position is not None:
            self.status = 'WAITING_ASSIGNMENT'
            return None
        # Preserve witnesses near target while waiting for f+1 independent claims.
        # Larger f may require witness rotation; not guaranteed by this search heuristic.
        if self.sensed and self.f <= 3:
            self.status = 'WAITING_TARGET'
            return None
        # Explore from local knowledge; prefer unknown cells near the center,
        # or nearby cells around a reported (unverified) target.
        center = ((self.grid.length+1)//2, (self.grid.breadth+1)//2)
        hints = set(self.claims.values())
        if hints:
            goals = {p for h in hints for p in self.grid.get_neighbors(*h)} - blocked
            nxt = self.path(goals - self.visited, blocked)
            if nxt is not None:
                return nxt
        cells = {(r,c) for r in range(1,self.grid.length+1) for c in range(1,self.grid.breadth+1)}
        goals = cells - self.visited - blocked
        if not goals:
            self.visited = {self.get_position()}
            goals = cells - self.visited - blocked
        if not self.claims:
            priority = sorted(goals, key=lambda p:(abs(p[0]-center[0])+abs(p[1]-center[1]), p))
            for goal in priority:
                nxt = self.path({goal}, blocked)
                if nxt is not None:
                    return nxt
        return self.path(goals, blocked)

    def cancel_active(self):
        if self.active is None or self.status == 'MOVING':
            return
        number, cell = self.active
        self.voter.release(self.robot_id, number, cell)
        self.broadcast('D_RELEASE', {'number': number, 'cell': cell})
        self.active = None
        self.grants.clear()

    def retry(self):
        self.failure_streak += 1
        self.replans += 1
        if self.failure_streak >= self.MAX_FAILURES or self.replans >= self.MAX_REPLANS:
            self.status = 'STALLED'
            return
        self.status = 'WAITING'
        # Different deterministic backoffs break many repeated contention cycles.
        rank = sorted([self.robot_id,*self.peers]).index(self.robot_id)
        self.later(0.11 + 0.037*(rank+1) + 0.023*(self.failure_streak%5), 'step')

    def step(self):
        if self.status in ('MOVING','COMPLETED','STALLED'):
            return
        if self.moves_completed >= self.MAX_MOVES or self.request_number >= self.MAX_REQUESTS or self.replans >= self.MAX_REPLANS:
            self.status = 'STALLED'
            return
        self.observe()
        if self.active:
            return
        self.status = 'WAITING'
        cell = self.choose_cell()
        if cell is None:
            if self.status in ('COMPLETED','WAITING_TARGET','WAITING_ASSIGNMENT'):
                return
            self.avoid.clear()
            self.retry()
            return
        self.request_number += 1
        number = self.request_number
        self.active = (number,cell)
        self.grants = set()
        self.wait_for.clear()
        self.status = 'REQUESTING'
        if self.voter.grant(self.robot_id,number,cell):
            self.grants.add(self.robot_id)
        self.broadcast('D_REQUEST', {'number': number, 'cell': cell, 'stamp':self.clock})
        self.later(0.5, 'timeout')
        self.maybe_move()

    def maybe_move(self):
        if self.status != 'REQUESTING' or self.active is None or len(self.grants) < self.quorum:
            return
        _, cell = self.active
        try:
            self.engine.request_move(self,*cell)
        except ValueError:
            self.move_denials += 1
            self.avoid.add(cell)
            self.cancel_active()
            self.retry()
            return
        self.status = 'MOVING'
        self.timer_generation += 1
        if self.plan is not None:
            self.post_commit_moves += 1
        if self.yield_cell == cell:
            self.yield_moves += 1

    def complete_move(self,row,col):
        old_number, old_cell = self.held
        self.row,self.col = row,col
        self.moves_completed += 1
        self.held = self.active
        self.active = None
        self.grants.clear()
        if self.yield_cell == self.get_position(): self.yield_cell = None
        self.visited.add(self.get_position())
        self.failure_streak = 0
        # Keep locally observed blocked cells across successful detours.
        self.voter.release(self.robot_id,old_number,old_cell)
        self.broadcast('D_RELEASE', {'number':old_number,'cell':old_cell})
        self.position_seq += 1
        self.positions[self.robot_id] = (self.position_seq,self.get_position())
        self.broadcast('D_POSITION', {'seq':self.position_seq,'cell':self.get_position()})
        self.status = 'WAITING'
        self.observe()
        self.later(0.01,'step')

    def receive_message(self, message):
        sender,kind,d = message.get('sender'),message.get('type'),message.get('content')
        if not isinstance(d,dict):
            self.rejected += 1; return
        if kind == 'D_RESEND' and sender == self.robot_id:
            # A timer is local, never accepted from a peer.
            super().send(d['receiver'],d['kind'],d['payload'])
            self.resends += 1
            return
        if kind == 'D_LOCAL_TIMER' and sender == self.robot_id:
            if d.get('generation') != self.timer_generation: return
            action = d.get('action')
            if action == 'startup':
                self.broadcast('D_READY', {'cell':self.get_position()})
                self.later(self.START_WINDOW,'ready')
            elif action == 'ready':
                self.started = True
                self.frozen_starts = {name:cell for name,cell in self.initial_positions.items() if name in self.ready}
                self.status = 'WAITING'
                self.step()
            elif action == 'timeout' and self.status == 'REQUESTING':
                self.timeouts += 1
                self.avoid.add(self.active[1])
                self.cancel_active()
                self.retry()
            elif action == 'step': self.step()
            return
        if sender not in self.peers or type(d.get('clock')) is not int or d['clock'] < 0:
            self.rejected += 1; return
        self.clock = max(self.clock,d['clock'])+1
        if kind in ('D_PREPARE','D_COMMIT'):
            ballot = {'target':self.target_ballot,'assignment':self.plan_ballot}.get(d.get('topic')) if isinstance(d.get('topic'),str) else None
            if ballot is None: self.rejected += 1; return
            ballot.ingest(sender,kind[2:],d.get('value'),d.get('topic'),d.get('epoch'))
            self.advance(); return
        if kind not in ('D_START','D_READY','D_CLAIM','D_POSITION','D_REQUEST','D_GRANT','D_RELEASE','D_WAIT','D_YIELD') or not self.valid_cell(d.get('cell')):
            self.rejected += 1; return
        cell = tuple(d['cell'])
        if kind == 'D_START':
            if not self.started and sender not in self.initial_positions:
                self.initial_positions[sender] = cell
                self.positions[sender] = (0,cell)
                self.voter.register_start(sender,cell)
            return
        if kind == 'D_READY':
            if not self.started and self.initial_positions.get(sender)==cell:
                self.ready.add(sender)
            return
        if kind == 'D_CLAIM':
            self.claims.setdefault(sender,cell)
            self.try_target(); return
        if kind == 'D_POSITION':
            seq = d.get('seq')
            if type(seq) is int and seq > self.positions.get(sender,(-1,None))[0]:
                prior = self.positions.get(sender)
                if prior is not None: self.avoid.discard(prior[1])
                self.positions[sender] = (seq,cell)
            return
        if kind == 'D_YIELD':
            # Only the certified owner of this cell may request that a robot
            # parked on it move aside. A valid certificate is never revoked.
            if (self.plan is not None and self.plan.get(sender) == cell and
                self.get_position() == cell and self.assigned_position != cell and
                self.status not in ('MOVING','STALLED','CRASHED') and self.yield_cell is None):
                blocked = {p for name,(_,p) in self.positions.items() if name != self.robot_id}
                blocked |= set(self.plan.values()) | {self.target_position} | self.avoid
                choices = sorted(p for p in self.grid.get_neighbors(*cell) if p not in blocked)
                if choices:
                    self.cancel_active()
                    self.yield_cell = choices[0]
                    self.status = 'WAITING'
                    self.later(0.01,'step')
            return
        number = d.get('number')
        if type(number) is not int or number < 0:
            self.rejected += 1; return
        if kind == 'D_RELEASE':
            self.voter.release(sender,number,cell); return
        if kind == 'D_REQUEST':
            if self.started and self.voter.grant(sender,number,cell):
                self.send(sender,'D_GRANT',{'number':number,'cell':cell})
            else:
                self.conflicts_deferred += 1
                self.send(sender,'D_WAIT',{'number':number,'cell':cell})
            return
        if self.active != (number,cell) or self.status != 'REQUESTING': return
        if kind == 'D_GRANT':
            self.grants.add(sender)
            self.maybe_move()
        elif kind == 'D_WAIT':
            self.wait_for.add(sender)


# ---- course_extensions ----
# Course-scoped enhancements to the integrated robot protocol.
# 
# ACK reliability is point-to-point fan-out, not Byzantine atomic broadcast.
# View rotation gates the deterministic assignment proposal; votes remain in the
# same immutable epoch. No general PBFT view transfer or arbitrary rollback.
from copy import deepcopy


def wait_cycle(edges, origin):
    """Return a cycle containing origin in a single-blocker dependency graph."""
    path = []
    node = origin
    while node is not None and node not in path:
        path.append(node)
        node = edges.get(node)
    return tuple(path) if node == origin else ()


class CourseDefender(IntegratedDefender):
    RELIABLE_TYPES = IntegratedDefender.RELIABLE_TYPES | {'D_DEP', 'D_VIEW_CHANGE', 'D_NEW_VIEW', 'D_SYNC_REQUEST'}
    ACK_INTERVAL = .09
    MAX_SENDS = 4
    VIEW_LIMIT = 12

    def __init__(self, robot_id, row, col, f):
        super().__init__(robot_id,row,col,f)
        self.tx_seq = 0
        self.pending_tx = {}
        self.rx_seen = set()
        self.acks = self.duplicate_packets = self.exhausted_packets = 0
        self.dependency_seq = 0
        self.dependencies = {}
        self.cycles_seen = self.cycle_yields = 0
        self.view = 0
        self.view_votes = {}
        self.view_sent = set()
        self.view_changes = 0
        self.view_proposals = {}
        self.candidate = None
        self.proposed_views = set()
        self.restart_enabled = False
        self.restarts = 0
        self.checkpoint = None
        self.recovering = False

    def local_event(self, delay, kind, content):
        self.engine.schedule_event(delay, 'MESSAGE_DELIVERY', {
            'sender':self.robot_id, 'receiver':self.robot_id,'type':kind,'content':content})

    def send(self, receiver, message_type, content):
        if message_type not in self.RELIABLE_TYPES:
            ReservationRobot.send(self,receiver,message_type,content)
            return
        self.tx_seq += 1
        seq = self.tx_seq
        payload = dict(content, _seq=seq)
        self.pending_tx[seq] = (receiver,message_type,payload,1)
        ReservationRobot.send(self,receiver,message_type,payload)
        self.local_event(self.ACK_INTERVAL,'D_ACK_TIMER',{'seq':seq})

    def retry_packet(self, seq):
        entry = self.pending_tx.get(seq)
        if entry is None: return
        receiver,kind,payload,count = entry
        if count >= self.MAX_SENDS:
            del self.pending_tx[seq]; self.exhausted_packets += 1; return
        self.pending_tx[seq] = (receiver,kind,payload,count+1)
        ReservationRobot.send(self,receiver,kind,payload)
        self.resends += 1
        self.local_event(self.ACK_INTERVAL,'D_ACK_TIMER',{'seq':seq})

    def primary(self, view):
        # Reverse deterministic order intentionally puts the scenario's highest
        # ID (often Byzantine) first. Membership is fixed and authenticated.
        names = sorted([self.robot_id,*self.peers], reverse=True)
        return names[view % len(names)]

    def cast(self, ballot, phase, value):
        if ballot is self.plan_ballot and phase == 'PREPARE':
            if self.candidate is None:
                self.candidate = value
                self.local_event(.35,'D_VIEW_TIMER',{'view':self.view})
            self.maybe_propose()
            self.accept_proposal()
            return
        super().cast(ballot,phase,value)

    def maybe_propose(self):
        if self.candidate is None or self.primary(self.view) != self.robot_id or self.view in self.proposed_views:
            return
        self.proposed_views.add(self.view)
        self.view_proposals[self.view] = self.candidate
        self.broadcast('D_NEW_VIEW',{'view':self.view,'value':self.candidate})

    def accept_proposal(self):
        if (self.candidate is not None and self.view_proposals.get(self.view) == self.candidate
                and self.plan_ballot.local_prepare is None):
            # Same epoch/value lock survives every view. A new primary cannot
            # change any honest robot's already cast vote.
            super().cast(self.plan_ballot,'PREPARE',self.candidate)
            self.advance()

    def advance_view(self):
        nxt = self.view+1
        if len(self.view_votes.get(nxt,set())) < self.quorum: return
        self.view = nxt
        self.view_changes += 1
        self.maybe_propose(); self.accept_proposal()
        self.local_event(.35,'D_VIEW_TIMER',{'view':self.view})

    def advertise_dependency(self, blocker):
        prior = self.dependencies.get(self.robot_id,(-1,None))
        if prior[1] == blocker: return
        self.dependency_seq += 1
        self.dependencies[self.robot_id] = (self.dependency_seq,blocker)
        self.broadcast('D_DEP',{'seq':self.dependency_seq,'blocker':blocker})

    def detect_cycle(self):
        edges = {name:item[1] for name,item in self.dependencies.items()}
        cycle = wait_cycle(edges,self.robot_id)
        if not cycle: return
        self.cycles_seen += 1
        if self.robot_id != max(cycle) or self.status in ('MOVING','STALLED','COMPLETED') or self.yield_cell is not None: return
        blocked = {p for name,(_,p) in self.positions.items() if name != self.robot_id}
        blocked |= set((self.plan or {}).values()) | {self.target_position} | self.avoid
        choices = sorted(p for p in self.grid.get_neighbors(*self.get_position()) if p not in blocked)
        if choices:
            self.cancel_active()
            self.yield_cell = choices[0]
            self.cycle_yields += 1
            self.advertise_dependency(None)
            self.status = 'WAITING'
            self.later(.01,'step')

    def choose_cell(self):
        cell = super().choose_cell()
        blocker = None
        # Advisory physical wait-for edge, not a claim that a quorum wait is
        # an AND-resource deadlock. A stale edge can only trigger safe rerouting.
        if cell is None and self.plan is not None and self.assigned_position is not None and self.assigned_position != self.get_position():
            blocker = next((n for n,(_,p) in self.positions.items() if n != self.robot_id and p == self.assigned_position),None)
        self.advertise_dependency(blocker)
        if blocker: self.detect_cycle()
        return cell

    def complete_move(self,row,col):
        super().complete_move(row,col)
        self.advertise_dependency(None)
        if self.restart_enabled and not self.restarts and self.plan is not None:
            # Crash only at a completed-move boundary. All grants, retirements,
            # votes, counters and reliable-message state are persisted together.
            infra = {'engine','messaging','grid','sensor','checkpoint'}
            self.checkpoint = deepcopy({k:v for k,v in self.__dict__.items() if k not in infra})
            self.recovering = True
            self.status = 'CRASHED'
            self.local_event(.12,'D_RESTART',{})

    def receive_message(self,message):
        sender,kind,d = message.get('sender'),message.get('type'),message.get('content')
        if not isinstance(d,dict): self.rejected += 1; return
        if self.recovering:
            if sender == self.robot_id and kind == 'D_RESTART':
                checkpoint = self.checkpoint
                self.__dict__.update(deepcopy(checkpoint))
                self.checkpoint = None
                self.restarts += 1
                self.recovering = False
                # Physical position did not change during this safe-boundary crash.
                self.timer_generation += 1
                for seq in list(self.pending_tx): self.retry_packet(seq)
                self.broadcast('D_POSITION',{'seq':self.position_seq,'cell':self.get_position()})
                self.broadcast('D_SYNC_REQUEST',{})
                self.later(.01,'step')
            return
        if sender == self.robot_id and kind == 'D_ACK_TIMER':
            self.retry_packet(d.get('seq')); return
        if sender == self.robot_id and kind == 'D_VIEW_TIMER':
            if self.plan_ballot.decision is not None or d.get('view') != self.view or self.view >= self.VIEW_LIMIT: return
            nxt = self.view+1
            if nxt not in self.view_sent:
                self.view_sent.add(nxt)
                self.view_votes.setdefault(nxt,set()).add(self.robot_id)
                self.broadcast('D_VIEW_CHANGE',{'view':nxt})
            self.advance_view(); return
        if kind == 'D_ACK':
            seq = d.get('seq')
            if type(seq) is int and seq in self.pending_tx and self.pending_tx[seq][0] == sender:
                del self.pending_tx[seq]; self.acks += 1
            return
        if sender in self.peers and kind in self.RELIABLE_TYPES and type(d.get('_seq')) is int:
            seq = d['_seq']
            ReservationRobot.send(self,sender,'D_ACK',{'seq':seq})
            key = (sender,seq)
            if key in self.rx_seen:
                self.duplicate_packets += 1; return
            self.rx_seen.add(key)
        if kind == 'D_SYNC_REQUEST' and sender in self.peers:
            self.send(sender,'D_POSITION',{'seq':self.position_seq,'cell':self.get_position()})
            return
        if kind in ('D_VIEW_CHANGE','D_NEW_VIEW','D_DEP'):
            if sender not in self.peers or type(d.get('clock')) is not int: return
            self.clock = max(self.clock,d['clock'])+1
            if kind == 'D_VIEW_CHANGE':
                view = d.get('view')
                if type(view) is int and view == self.view+1:
                    self.view_votes.setdefault(view,set()).add(sender)
                    self.advance_view()
            elif kind == 'D_NEW_VIEW':
                view = d.get('view')
                if type(view) is int and 0 <= view <= self.VIEW_LIMIT and sender == self.primary(view):
                    val = self.plan_ballot.normalized(d.get('value'))
                    if val is not None: self.view_proposals.setdefault(view,val)
                    self.accept_proposal()
            else:
                seq,blocker = d.get('seq'),d.get('blocker')
                if type(seq) is int and seq > self.dependencies.get(sender,(-1,None))[0] and (blocker is None or blocker in [self.robot_id,*self.peers]):
                    self.dependencies[sender]=(seq,blocker); self.detect_cycle()
            return
        super().receive_message(message)
