"""FastAPI interface for replaying real Robot Attack simulation events."""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, StrictInt

from api.simulation_service import simulate

app = FastAPI(title='Robot Attack Simulation API', version='0.1.0')
app.add_middleware(
    CORSMiddleware,
    allow_origins=['http://localhost:5173', 'http://127.0.0.1:5173'],
    allow_methods=['GET', 'POST'],
    allow_headers=['*'],
)


@app.get('/api/health')
def health():
    return {'status': 'ok'}


@app.get('/api/cases')
def list_cases():
    return {'cases': [
        {'id': 'A', 'title': 'Known target and starts'},
        {'id': 'B', 'title': 'Unknown target; known starts'},
        {'id': 'C', 'title': 'Unknown target; random starts'},
        {'id': 'D', 'title': 'Restricted malicious-robot demonstration'},
        {'id': 'D2', 'title': 'Integrated Byzantine-aware coordination'},
    ]}


@app.get('/api/simulations/{case_name}')
def run_simulation(case_name: str, seed: int = Query(default=17, ge=0, le=100000),
                   rows: int = Query(default=7, ge=5, le=15), cols: int = Query(default=7, ge=5, le=15),
                   robots: int = Query(default=5, ge=1, le=16), malicious: int = Query(default=1, ge=1, le=5),
                   layout: str = 'near', fault: str = 'baseline', configurable: bool = False):
    if case_name.upper() not in ('A', 'B', 'C', 'D', 'D2'):
        raise HTTPException(status_code=404, detail='Unknown scenario')
    try:
        if case_name.upper() == 'D2':
            if (not (4 <= malicious <= 5 and robots-malicious >= 4 and robots < 3*malicious+1) if fault=='mobile_over_budget' else not (1 <= malicious <= 5 and robots >= 3*malicious+1 and robots-malicious >= 4)) or robots >= rows*cols:
                raise HTTPException(status_code=422,detail='Require k>=3f+1 and at least four benign robots')
            if layout not in ('near','random') or fault not in ('baseline','silent','duplicate','delay','transient_loss','loss','early','crash','within_budget_crash','contention','course','course_loss','course_restart','mobile','mobile_over_budget'):
                raise HTTPException(status_code=422,detail='Unsupported layout or fault')
            return simulate(case_name, seed=seed,length=rows,breadth=cols,k=robots,f=malicious,layout=layout,fault=fault)
        if configurable and case_name.upper() in ('A','B','C'):
            if robots < 4 or robots > 10 or robots >= rows*cols:
                raise HTTPException(status_code=422,detail='Interior target needs at least four robots')
            return simulate(case_name,seed=seed,configurable=True,length=rows,breadth=cols,k=robots)
        return simulate(case_name, seed=seed)
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=500, detail=f'Simulation adapter error: {error}') from error


class CustomConfiguration(BaseModel):
    """Environment inputs, not robot knowledge. Coordinates are one-based."""
    case: str
    rows: StrictInt
    cols: StrictInt
    robots: StrictInt
    seed: StrictInt = 17
    malicious: StrictInt = 0
    target: tuple[StrictInt, StrictInt]
    starts: list[tuple[StrictInt, StrictInt]] | None = None
    fault: str = 'baseline'


@app.post('/api/simulations/custom')
def run_custom_simulation(config: CustomConfiguration):
    case = config.case.upper()
    rows, cols, k, f = config.rows, config.cols, config.robots, config.malicious
    def require(condition, message):
        if not condition:
            raise HTTPException(status_code=422, detail=message)
    require(case in ('A', 'B', 'C', 'D', 'D2'), 'Choose case A, B, C or D')
    require(5 <= rows <= 15 and 5 <= cols <= 15, 'Grid dimensions must be 5–15')
    max_robots = 16 if case in ('D', 'D2') else 10
    require(1 <= k <= max_robots and k < rows * cols, f'Choose 1–{max_robots} robots with enough free cells')
    require(0 <= config.seed <= 100000, 'Seed must be 0–100000')
    tr, tc = config.target
    require(1 <= tr <= rows and 1 <= tc <= cols, 'Target outside grid')
    guard_count = int(tr > 1) + int(tr < rows) + int(tc > 1) + int(tc < cols)
    if case in ('D', 'D2'):
        if config.fault == 'mobile_over_budget':
            require(4 <= f <= 5 and k-f >= 4 and k < 3*f+1, 'Over-budget experiment requires 4–5 attackers, at least four defenders and k < 3f+1')
        else:
            require(1 <= f <= 5 and k >= 3*f+1 and k-f >= 4, 'Case D requires k≥3f+1 and four benign robots')
        require(guard_count == 4, 'Integrated Case D requires an interior target')
        require(config.fault in ('baseline','silent','duplicate','delay','transient_loss','loss','early','crash','within_budget_crash','contention','course','course_loss','course_restart','mobile','mobile_over_budget'), 'Unsupported fault')
    else:
        require(f == 0 and config.fault == 'baseline', 'Fault settings apply only to Case D')
        require(k >= guard_count, 'Not enough robots to cover the target neighbors')
    if config.starts is not None:
        require(len(config.starts) == k and len(set(config.starts)) == k, 'Provide one distinct starting cell per robot')
        require(all(1 <= r <= rows and 1 <= c <= cols and (r,c) != config.target for r,c in config.starts), 'Robot starts must be free cells inside the grid')
    # The existing runners establish each case’s initial knowledge; the
    # environment settings are not broadcast as extra robot knowledge.
    args = dict(seed=config.seed, length=rows, breadth=cols, k=k,
                target_position=config.target, starts=config.starts)
    if case in ('D','D2'):
        return simulate('D2', **args, f=f, layout='random', fault=config.fault)
    return simulate(case, **args, configurable=True)
