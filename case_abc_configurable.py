"""Shared configurable A/B/C mode; preserve original runners as baselines."""
import argparse, contextlib, io, json, random
from case_d_integrated import AuditedEngine, BoundedLossNetwork
from simulation.course_extensions import CourseDefender
from simulation.grid import Grid
from simulation.target import Target
from simulation.sensor import TargetSensor


def run_configurable_case(case, seed=17, length=7, breadth=7, k=4, target_position=None, starts=None):
    case = case.upper()
    if case not in 'ABC' or len(case)!=1: raise ValueError('Choose A, B or C')
    if type(k) is not int or k<1 or k>=length*breadth: raise ValueError('Invalid robot count')
    grid = Grid(length,breadth)
    cell = tuple(target_position or ((length+1)//2,(breadth+1)//2))
    required = set(grid.get_neighbors(*cell))
    if k<len(required): raise ValueError('Not enough robots to surround target')
    target = Target(*cell)
    pool = [(r,c) for r in range(1,length+1) for c in range(1,breadth+1) if (r,c)!=cell]
    if starts is None:
        if case=='C': starts=random.Random(seed).sample(pool,k)
        else:
            # Fixed known deployment, corners first. Extra cells chosen by
            # deterministic row-major order, independent of robot decisions.
            corners=list(dict.fromkeys([(1,1),(1,breadth),(length,1),(length,breadth)]))
            ordered=[p for p in corners if p in pool]+[p for p in pool if p not in corners]
            starts=ordered[:k]
    starts=[tuple(p) for p in starts]
    if len(starts)!=k or len(set(starts))!=k or any(p not in pool for p in starts): raise ValueError('Invalid starts')
    engine=AuditedEngine(); engine.set_environment(grid,target)
    network=BoundedLossNetwork(engine); engine.set_messaging(network)
    sensor=TargetSensor(target)
    robots=[CourseDefender(f'R{i+1}',*p,0) for i,p in enumerate(starts)]
    names=[r.robot_id for r in robots]
    for r in robots: engine.register_robot(r); network.register_robot(r)
    known=dict(zip(names,starts))
    for r in robots:
        r.setup(engine,network,[n for n in names if n!=r.robot_id],grid,sensor)
        # In A/B all initial positions are known. In C they are learned only
        # by authenticated START messages. No direct simulator occupancy reads.
        if case in ('A','B'):
            r.initial_positions=known.copy()
            r.positions={n:(0,p) for n,p in known.items()}
            for n,p in known.items():r.voter.register_start(n,p)
        # A has prior target knowledge, so no sensor-based discovery is needed.
        if case=='A':r.claims[r.robot_id]=cell; r.sensed=True
        r.MAX_MOVES=max(r.MAX_MOVES,4*length*breadth)
        r.MAX_REQUESTS=max(r.MAX_REQUESTS,8*length*breadth)
        r.MAX_REPLANS=max(r.MAX_REPLANS,8*length*breadth)
    for r in robots:r.start()
    engine.run()
    plans=[r.plan_ballot.decision for r in robots]
    agreed=bool(plans) and plans[0] is not None and all(p==plans[0] for p in plans)
    surrounded=required.issubset({r.get_position() for r in robots})
    safety=not engine.authorization_conflicts and not engine.invalid_certificates
    result={'case':case,'seed':seed,'grid':f'{length}x{breadth}','k':k,
        'success':bool(agreed and surrounded and safety),'agreed':agreed,'surrounded':surrounded,
        'protocol_safety':safety,'authorization_conflicts':engine.authorization_conflicts,
        'invalid_certificates':engine.invalid_certificates,'moves':sum(r.moves_completed for r in robots),
        'messages':sum(r.messages_sent for r in robots),'time':round(engine.current_time,4),
        'stalled':sum(r.status=='STALLED' for r in robots),'acks':sum(r.acks for r in robots),
        'positions':{r.robot_id:r.get_position() for r in robots},'statuses':{r.robot_id:r.status for r in robots}}
    result['status']='PASS' if result['success'] else 'INCOMPLETE'
    return robots,engine,grid,target,result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--case',choices=list('ABC'),required=True)
    p.add_argument('--seed',type=int,default=17);p.add_argument('--rows',type=int,default=7);p.add_argument('--cols',type=int,default=7);p.add_argument('--robots',type=int,default=4)
    a=p.parse_args()
    with contextlib.redirect_stdout(io.StringIO()):
        *_,out=run_configurable_case(a.case,a.seed,a.rows,a.cols,a.robots)
    print(json.dumps(out,indent=2))
