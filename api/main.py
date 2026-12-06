"""FastAPI interface for replaying real Robot Attack simulation events."""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from api.simulation_service import simulate

app = FastAPI(title='Robot Attack Simulation API', version='0.1.0')
app.add_middleware(
    CORSMiddleware,
    allow_origins=['http://localhost:5173', 'http://127.0.0.1:5173'],
    allow_methods=['GET'],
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
                   robots: int = Query(default=5, ge=1, le=10), malicious: int = Query(default=1, ge=1, le=3),
                   layout: str = 'near', fault: str = 'baseline', configurable: bool = False):
    if case_name.upper() not in ('A', 'B', 'C', 'D', 'D2'):
        raise HTTPException(status_code=404, detail='Unknown scenario')
    try:
        if case_name.upper() == 'D2':
            if robots < 3*malicious+1 or robots-malicious < 4 or robots >= rows*cols:
                raise HTTPException(status_code=422,detail='Require k>=3f+1 and at least four benign robots')
            if layout not in ('near','random') or fault not in ('baseline','silent','duplicate','delay','transient_loss','loss','early','crash','within_budget_crash','contention','course','course_loss','course_restart'):
                raise HTTPException(status_code=422,detail='Unsupported layout or fault')
            return simulate(case_name, seed=seed,length=rows,breadth=cols,k=robots,f=malicious,layout=layout,fault=fault)
        if configurable and case_name.upper() in ('A','B','C'):
            if robots < 4 or robots >= rows*cols:
                raise HTTPException(status_code=422,detail='Interior target needs at least four robots')
            return simulate(case_name,seed=seed,configurable=True,length=rows,breadth=cols,k=robots)
        return simulate(case_name, seed=seed)
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=500, detail=f'Simulation adapter error: {error}') from error
