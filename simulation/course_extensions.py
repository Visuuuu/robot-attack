"""Course-scoped enhancements to the integrated robot protocol.

ACK reliability is point-to-point fan-out, not Byzantine atomic broadcast.
View rotation gates the deterministic assignment proposal; votes remain in the
same immutable epoch. No general PBFT view transfer or arbitrary rollback.
"""
from copy import deepcopy
from simulation.case_d_integrated import IntegratedDefender
from simulation.reservation_robot import ReservationRobot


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
