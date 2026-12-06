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


if __name__ == '__main__':
    unittest.main()
