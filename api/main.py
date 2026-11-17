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
    ]}


@app.get('/api/simulations/{case_name}')
def run_simulation(case_name: str, seed: int = Query(default=17, ge=0, le=100000)):
    if case_name.upper() not in ('A', 'B', 'C', 'D'):
        raise HTTPException(status_code=404, detail='Unknown scenario')
    try:
        return simulate(case_name, seed=seed)
    except Exception as error:
        raise HTTPException(status_code=500, detail=f'Simulation adapter error: {error}') from error
