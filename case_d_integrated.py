"""End-to-end Case D runner. The scenario builder/observer never chooses routes."""
import argparse, contextlib, io, json, random
from simulation.case_d_integrated import IntegratedDefender
from simulation.course_extensions import CourseDefender
from simulation.case_d_robot import ByzantineRobot
from simulation.authenticated_fault_messaging import AuthenticatedFaultMessaging
from simulation.engine import SimulationEngine
from simulation.grid import Grid
from simulation.sensor import TargetSensor
from simulation.target import Target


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
        super().request_move(robot,row,col)
        if isinstance(robot, IntegratedDefender):
            self.live[cell] = robot.robot_id

    def complete_movement(self, data):
        if isinstance(data['robot'],IntegratedDefender):
            self.live.pop(data['from'],None)
        super().complete_movement(data)


def run_integrated_case_d(seed=17,length=7,breadth=7,k=5,f=1,layout='near',fault='baseline',target_position=None,starts=None):
    if type(k) is not int or type(f) is not int or f<1 or k<3*f+1:
        raise ValueError('Require f>=1 and k>=3f+1')
    if k-f<4:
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
            starts=(near+extras[:k-f-len(near)]+[diagonal]+extras[k-f-len(near):k-len(near)-1])[:k]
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
    elif fault not in ('baseline','silent','early','crash','within_budget_crash','contention','course','course_restart'): raise ValueError('Unknown fault scenario')
    sensor=TargetSensor(target)
    # In the within-budget scenario, one faulty identity crashes instead of
    # behaving Byzantine; it has announced its initial physical occupancy.
    # Swap that robot to a non-guard start away from the primary approach.
    benign_count=k-f+(fault=='within_budget_crash')
    robot_class = CourseDefender if fault in ('course','course_loss','course_restart') else IntegratedDefender
    defenders=[robot_class(f'R{i+1}',*p,f) for i,p in enumerate(starts[:benign_count])]
    attackers=[ByzantineRobot(f'R{i+1}',*p) for i,p in enumerate(starts[benign_count:],start=benign_count)]
    all_robots=defenders+attackers
    for robot in all_robots:
        engine.register_robot(robot); network.register_robot(robot)
    names=[r.robot_id for r in all_robots]
    for r in defenders: r.setup(engine,network,[n for n in names if n!=r.robot_id],grid,sensor)
    for a in attackers:
        a.configure_attacker(network)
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
    if fault=='contention':
        # A Byzantine may request locks but must not gain multiple identities.
        # Delayed stale requests after a release are rejected by each voter.
        for a in attackers:
            for r in defenders:
                network.send_message(a,r.robot_id,'D_RELEASE',{'number':99,'cell':(1,1),'clock':8})
                network.send_message(a,r.robot_id,'D_REQUEST',{'number':99,'cell':(1,1),'clock':9,'stamp':8})
    engine.run()
    alive=[r for r in defenders if r.status!='CRASHED']
    plans=[r.plan_ballot.decision for r in alive]
    agreed=bool(plans) and all(p is not None and p==plans[0] for p in plans)
    certified=all(r.target_position==target_position for r in alive) and agreed
    covered=guards.issubset({r.get_position() for r in alive})
    intruded=early or any(a.get_position() in guards for a in attackers)
    # After completion, physically attempt one neighbor step if available.
    blocked=0
    if covered:
        for a in attackers:
            for cell in sorted(guards.intersection(grid.get_neighbors(*a.get_position()))):
                try: engine.request_move(a,*cell); intruded=True
                except ValueError: blocked+=1
    if engine.events: engine.run()
    safety=engine.authorization_conflicts==0 and engine.invalid_certificates==0
    success=certified and covered and safety and not intruded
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
    return defenders,attackers,engine,result


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--seed',type=int,default=17); p.add_argument('--rows',type=int,default=7); p.add_argument('--cols',type=int,default=7)
    p.add_argument('--robots',type=int,default=5); p.add_argument('--malicious',type=int,default=1); p.add_argument('--layout',choices=['near','random'],default='near')
    p.add_argument('--fault',choices=['baseline','silent','duplicate','delay','transient_loss','loss','early','crash','within_budget_crash','contention','course','course_loss','course_restart'],default='baseline'); a=p.parse_args()
    with contextlib.redirect_stdout(io.StringIO()):
        _,_,_,out=run_integrated_case_d(a.seed,a.rows,a.cols,a.robots,a.malicious,a.layout,a.fault)
    print(json.dumps(out,indent=2))
