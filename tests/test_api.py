"""API adapter regression tests: real simulation events, no invented moves."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from api.main import app


class SimulationAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health_and_case_catalog(self):
        self.assertEqual(self.client.get('/api/health').json(), {'status': 'ok'})
        ids = [case['id'] for case in self.client.get('/api/cases').json()['cases']]
        self.assertEqual(ids, ['A', 'B', 'C', 'D', 'D2'])

    def test_integrated_case_d_endpoint(self):
        data = self.client.get('/api/simulations/D2').json()
        self.assertTrue(data['success'],data)
        self.assertEqual(data['status'],'CONDITIONAL_PASS')
        self.assertTrue(data['metrics']['certified'])
        self.assertGreater(data['metrics']['post_commit_moves'],0)
        self.assertEqual(data['metrics']['authorization_conflicts'],0)
        data = self.client.get('/api/simulations/D2?robots=7&malicious=2&rows=9&cols=9').json()
        self.assertEqual(len(data['initial_robots']),7)
        self.assertEqual(sum(r['malicious'] for r in data['initial_robots']),2)
        self.assertEqual(data['grid'],{'rows':9,'cols':9})
        self.assertTrue(data['metrics']['protocol_safety'])
        self.assertEqual(self.client.get('/api/simulations/D2?robots=5&malicious=3').status_code,422)

    def test_invalid_case_and_seed(self):
        self.assertEqual(self.client.get('/api/simulations/Z').status_code, 404)
        self.assertEqual(self.client.get('/api/simulations/C?seed=-1').status_code, 422)
        self.assertEqual(self.client.get('/api/simulations/C?seed=bad').status_code, 422)

    def test_all_cases_produce_grid_and_engine_events(self):
        for scenario in 'ABCD':
            with self.subTest(scenario=scenario):
                response = self.client.get('/api/simulations/' + scenario)
                self.assertEqual(response.status_code, 200, response.text)
                data = response.json()
                self.assertEqual(data['grid'], {'rows': 7, 'cols': 7})
                self.assertEqual(data['target'], [4, 4])
                self.assertEqual(len(data['initial_robots']), 5 if scenario == 'D' else 4)
                self.assertTrue(data['timeline'])
                self.assertGreater(data['events_processed'], 0)
                self.assertFalse(data['events_truncated'])
                self.assertEqual(data['status'], 'RESTRICTED_PASS' if scenario == 'D' else 'PASS')

    def test_replay_matches_actual_final_positions(self):
        for scenario in 'ABCD':
            with self.subTest(scenario=scenario):
                data = self.client.get('/api/simulations/' + scenario).json()
                positions = {robot['id']: robot['position'] for robot in data['initial_robots']}
                for event in data['timeline']:
                    if event['type'] == 'move_completed':
                        self.assertEqual(positions[event['robot_id']], event['from'])
                        positions[event['robot_id']] = event['to']
                self.assertEqual(positions, {
                    robot['id']: robot['position'] for robot in data['final_robots']
                })

    def test_case_c_seed_is_reproducible(self):
        first = self.client.get('/api/simulations/C?seed=17').json()
        second = self.client.get('/api/simulations/C?seed=17').json()
        self.assertEqual(first['timeline'], second['timeline'])
        self.assertEqual(first['final_robots'], second['final_robots'])

    def test_events_are_chronologically_ordered(self):
        data = self.client.get('/api/simulations/B').json()
        times = [event['time'] for event in data['timeline']]
        self.assertEqual(times, sorted(times))
        self.assertTrue(any(event['type'] == 'message' for event in data['timeline']))
        self.assertTrue(any(event['type'] == 'move_completed' for event in data['timeline']))

    def test_concurrent_requests_do_not_mix_traces(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda c: self.client.get('/api/simulations/' + c).json(), 'AB'))
        for case, data in zip('AB', responses):
            self.assertEqual(data['case'], case)
            self.assertTrue(data['success'])
            self.assertEqual(data['events_processed'], len(data['timeline']))


    def test_custom_arena_all_four_cases(self):
        starts = [[3,5],[4,7],[6,5],[4,3]]
        for case in ('A','B','C','D'):
            with self.subTest(case=case):
                is_d = case == 'D'
                cells = starts + ([[3,4]] if is_d else [])
                response = self.client.post('/api/simulations/custom', json={
                    'case':case,'rows':8,'cols':10,'robots':len(cells),
                    'malicious':int(is_d),'target':[4,5],'starts':cells})
                self.assertEqual(response.status_code,200,response.text[:400])
                result = response.json()
                self.assertTrue(result['success'],result['metrics'])
                self.assertEqual(result['grid'],{'rows':8,'cols':10})
                self.assertEqual(result['target'],[4,5])
                self.assertEqual([r['position'] for r in result['initial_robots']],cells)
                self.assertEqual([r['id'] for r in result['initial_robots'] if r['malicious']],['R5'] if is_d else [])
                self.assertTrue(result['metrics']['protocol_safety'])
                self.assertFalse(result['events_truncated'])
                positions = {r['id']:r['position'] for r in result['initial_robots']}
                for event in result['timeline']:
                    if event['type']=='move_completed':
                        self.assertEqual(positions[event['robot_id']],event['from'])
                        positions[event['robot_id']]=event['to']
                self.assertEqual(positions,{r['id']:r['position'] for r in result['final_robots']})

    def test_custom_validation(self):
        valid = dict(case='C',rows=8,cols=10,robots=4,target=[4,5],starts=[[3,5],[4,7],[6,5],[4,3]])
        invalid = [dict(rows=16),dict(cols=4),dict(robots=11),dict(robots=3,starts=None),
                   dict(target=[0,5]),dict(target=[3,5]),dict(starts=[[1,1]]*4),
                   dict(starts=[[0,1],[1,2],[1,3],[1,4]]),dict(starts=[[1,1]]),
                   dict(robots=4.5),dict(target=[4.5,5]),dict(malicious=1),dict(fault='early'),
                   dict(case='D',malicious=1),dict(case='D',robots=5,malicious=2,starts=None),
                   dict(case='D',robots=5,malicious=1,starts=None,target=[1,1]),
                   dict(case='D',robots=5,malicious=1,starts=None,fault='unknown')]
        for changes in invalid:
            with self.subTest(changes=changes):
                response=self.client.post('/api/simulations/custom',json={**valid,**changes})
                self.assertEqual(response.status_code,422,response.text[:400])

    def test_custom_seeded_random_and_cors(self):
        payload=dict(case='C',rows=7,cols=8,robots=4,target=[4,4],seed=19)
        a=self.client.post('/api/simulations/custom',json=payload).json()
        b=self.client.post('/api/simulations/custom',json=payload).json()
        self.assertEqual(a['initial_robots'],b['initial_robots'])
        self.assertEqual(a['timeline'],b['timeline'])
        cors=self.client.options('/api/simulations/custom',headers={'Origin':'http://localhost:5173','Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'content-type'})
        self.assertEqual(cors.status_code,200)
        self.assertIn('POST',cors.headers['access-control-allow-methods'])

    def test_custom_initial_knowledge_is_case_specific(self):
        from unittest.mock import patch
        from simulation.byzantine import IntegratedDefender
        original=IntegratedDefender.start
        observed=[]
        def observe(robot):
            observed.append((len(robot.initial_positions),dict(robot.claims),robot.target_position))
            return original(robot)
        for case in ('A','B','C','D'):
            with self.subTest(case=case):
                observed.clear()
                cells=[[3,5],[4,7],[6,5],[4,3]]+([[3,4]] if case=='D' else [])
                with patch.object(IntegratedDefender,'start',observe):
                    response=self.client.post('/api/simulations/custom',json=dict(case=case,rows=8,cols=10,robots=len(cells),malicious=int(case=='D'),target=[4,5],starts=cells))
                self.assertEqual(response.status_code,200)
                self.assertEqual(len(observed),4)
                for known,claims,target in observed:
                    self.assertEqual(known,4 if case in ('A','B') else 1)
                    self.assertEqual(list(claims.values()),[(4,5)] if case=='A' else [])
                    self.assertIsNone(target)

    def test_mobile_attacker_outcomes_and_replay(self):
        scenarios = [
            ('mobile',5,1,[[3,4],[4,6],[6,4],[4,2],[7,7]],'DEFENSE_SUCCESS',0),
            ('mobile',5,1,[[1,1],[1,7],[7,1],[7,7],[3,3]],'TARGET_COMPROMISED',1),
            ('mobile',16,5,[[4,2],[4,6],[6,4],[3,4],[7,1],[1,6],[2,6],[1,1],[7,2],[3,1],[7,3],[3,3],[2,7],[2,3],[6,6],[2,2]],'TARGET_COMPROMISED',2),
            ('mobile_over_budget',9,5,[[4,2],[4,6],[6,4],[3,4],[3,3],[7,1],[1,6],[2,6],[1,1]],'TARGET_COMPROMISED',3),
            ('mobile_over_budget',8,4,[[1,1],[1,7],[7,1],[7,7],[2,4],[4,6],[6,4],[4,2]],'FULL_TAKEOVER',4),
            ('mobile_over_budget',9,5,[[1,1],[1,7],[7,1],[7,7],[2,4],[4,6],[6,4],[4,2],[7,5]],'FULL_TAKEOVER',4),
        ]
        for fault,k,f,starts,status,occupied in scenarios:
            with self.subTest(status=status):
                response=self.client.post('/api/simulations/custom',json=dict(case='D',rows=7,cols=7,robots=k,malicious=f,target=[4,4],starts=starts,fault=fault))
                self.assertEqual(response.status_code,200,response.text[:400])
                data=response.json(); metrics=data['metrics']
                self.assertEqual(data['status'],status)
                self.assertEqual(metrics['attacker_guard_cells'],occupied)
                self.assertGreater(metrics['attacker_moves'],0)
                self.assertEqual(metrics['fault_bound_exceeded'],fault=='mobile_over_budget')
                self.assertEqual(metrics['occupied_guard_cells'],4)
                self.assertEqual(metrics['benign_guard_cells'],4-occupied)
                self.assertEqual(metrics['termination_reason'],'FULL_TAKEOVER' if occupied==4 else 'PERIMETER_COMPROMISED' if occupied else 'DEFENSE_SUCCESS')
                self.assertEqual(metrics['first_breach_time'] is None,occupied==0)
                if 0<occupied<4:
                    self.assertGreater(metrics['time'],metrics['first_breach_time'])
                if occupied==4:
                    self.assertEqual(data['timeline'][-1]['type'],'move_completed')
                    self.assertGreater(metrics['unprocessed_events'],0)
                self.assertEqual(data['success'],status=='DEFENSE_SUCCESS')
                positions={r['id']:r['position'] for r in data['initial_robots']}
                for event in data['timeline']:
                    if event['type']=='move_completed':
                        self.assertEqual(positions[event['robot_id']],event['from'])
                        self.assertNotIn(event['to'],positions.values())
                        self.assertEqual(sum(abs(a-b) for a,b in zip(event['from'],event['to'])),1)
                        positions[event['robot_id']]=event['to']
                self.assertEqual(positions,{r['id']:r['position'] for r in data['final_robots']})
                self.assertFalse(data['events_truncated'])

    def test_mobile_over_budget_requires_explicit_mode(self):
        config=dict(case='D',rows=7,cols=7,robots=8,malicious=4,target=[4,4])
        self.assertEqual(self.client.post('/api/simulations/custom',json={**config,'fault':'mobile'}).status_code,422)
        self.assertEqual(self.client.post('/api/simulations/custom',json={**config,'fault':'mobile_over_budget','malicious':3}).status_code,422)

    def test_expanded_fault_population_bounds(self):
        for k,f in [(13,4),(16,5)]:
            with self.subTest(k=k,f=f):
                payload=dict(case='D',rows=7,cols=7,robots=k,malicious=f,target=[4,4],fault='mobile')
                response=self.client.post('/api/simulations/custom',json=payload)
                self.assertEqual(response.status_code,200,response.text[:200])
                data=response.json()
                self.assertNotEqual(data['status'],'ERROR')
                self.assertEqual(sum(r['malicious'] for r in data['initial_robots']),f)
                self.assertFalse(data['metrics']['fault_bound_exceeded'])
                self.assertEqual(self.client.post('/api/simulations/custom',json={**payload,'robots':k-1}).status_code,422)
                self.assertEqual(self.client.post('/api/simulations/custom',json={**payload,'fault':'mobile_over_budget'}).status_code,422)
                get=self.client.get(f'/api/simulations/D2?robots={k}&malicious={f}&fault=mobile')
                self.assertEqual(get.status_code,200)
                self.assertNotEqual(get.json()['status'],'ERROR')
        self.assertEqual(self.client.post('/api/simulations/custom',json={**payload,'robots':17}).status_code,422)
        self.assertEqual(self.client.post('/api/simulations/custom',json={**payload,'malicious':6}).status_code,422)

    def test_initial_full_takeover_stops_before_processing_events(self):
        payload=dict(case='D',rows=7,cols=7,robots=8,malicious=4,target=[4,4],fault='mobile_over_budget',starts=[[1,1],[1,7],[7,1],[7,7],[3,4],[4,3],[4,5],[5,4]])
        data=self.client.post('/api/simulations/custom',json=payload).json()
        self.assertEqual(data['status'],'FULL_TAKEOVER')
        self.assertEqual(data['metrics']['first_breach_time'],0)
        self.assertEqual(data['events_processed'],0)
        self.assertEqual(data['metrics']['attacker_moves'],0)
        self.assertEqual(data['metrics']['occupied_guard_cells'],4)

    def test_large_run_keeps_complete_trace(self):
        data=self.client.post('/api/simulations/custom',json=dict(case='C',rows=15,cols=15,robots=10,target=[4,4],starts=[[2,12],[4,10],[2,8],[9,8],[10,13],[10,3],[10,9],[7,10],[7,12],[5,12]])).json()
        self.assertGreater(data['events_processed'],20000)
        self.assertEqual(data['events_processed'],len(data['timeline']))
        self.assertFalse(data['events_truncated'])
        positions={r['id']:r['position'] for r in data['initial_robots']}
        for event in data['timeline']:
            if event['type']=='move_completed': positions[event['robot_id']]=event['to']
        self.assertEqual(positions,{r['id']:r['position'] for r in data['final_robots']})


if __name__ == '__main__':
    unittest.main()
