"""End-to-end Case D regressions and negative guarantees (not proof by testing)."""
import contextlib
import io
import unittest
from case_d_integrated import run_integrated_case_d
from simulation.case_d_integrated import CellVoter


class IntegratedCaseDTests(unittest.TestCase):
    def run_case(self, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            return run_integrated_case_d(**kwargs)

    def test_certified_plan_controls_real_moves(self):
        robots, _, engine, out = self.run_case()
        self.assertTrue(out['success'], out)
        self.assertGreater(out['post_commit_moves'], 0)
        self.assertGreater(out['post_defense_attempts_blocked'], 0)
        self.assertEqual(out['authorization_conflicts'], 0)
        self.assertEqual(out['invalid_certificates'], 0)
        for robot in robots:
            self.assertIsNotNone(robot.target_ballot.decision_certificate)
            self.assertIsNotNone(robot.plan_ballot.decision_certificate)
            self.assertEqual(robot.assigned_position, robot.get_position())
            self.assertEqual(len(robot.plan_ballot.decision_certificate),4)
        self.assertTrue(all(r.plan==robots[0].plan for r in robots))

    def test_multiple_byzantine_robots_and_faults(self):
        for k,f in ((5,1),(7,2),(10,3)):
            for fault in ('baseline','silent','duplicate','delay','transient_loss','contention','within_budget_crash'):
                with self.subTest(k=k,f=f,fault=fault):
                    _,_,_,out = self.run_case(seed=0,length=9,breadth=9,k=k,f=f,fault=fault)
                    self.assertTrue(out['success'],out)
                    self.assertEqual(out['quorum'],k-f)
                    self.assertTrue(out['protocol_safety'],out)

    def test_random_layout_and_off_center_target(self):
        _,_,_,out=self.run_case(seed=0,length=9,breadth=9,layout='random')
        self.assertTrue(out['success'],out)
        _,_,_,out=self.run_case(seed=17,length=9,breadth=10,target_position=(4,6))
        self.assertTrue(out['protocol_safety'],out)

    def test_loss_and_over_budget_crash_do_not_authorize_without_quorum(self):
        for fault in ('loss','crash'):
            _,_,_,out=self.run_case(fault=fault)
            self.assertFalse(out['success'],out)
            self.assertTrue(out['protocol_safety'],out)
            self.assertEqual(out['authorizations'],0)

    def test_early_intrusion_is_not_mislabeled_success(self):
        _,_,_,out=self.run_case(fault='early')
        self.assertTrue(out['attacker_reached_neighbor'],out)
        self.assertFalse(out['success'],out)
        self.assertTrue(out['protocol_safety'],out)

    def test_startup_crash_within_budget_excluded_from_plan(self):
        robots,_,_,out=self.run_case(k=7,f=2,length=9,breadth=9,fault='within_budget_crash')
        self.assertTrue(out['success'],out)
        self.assertEqual(out['actual_byzantine'],1)
        self.assertEqual(out['crashed'],1)
        self.assertEqual(robots[-1].status,'CRASHED')
        self.assertNotIn(robots[-1].robot_id,robots[0].plan)
        self.assertTrue(out['protocol_safety'])

    def test_replayed_request_cannot_restore_retired_lock(self):
        v=CellVoter(); cell=(2,3)
        v.release('R1',4,cell)
        self.assertFalse(v.grant('R1',4,cell))
        self.assertTrue(v.grant('R2',8,cell))
        self.assertFalse(v.grant('R1',5,cell))
        v.release('R1',5,cell)
        self.assertEqual(v.locks[cell],('R2',8))
        v.release('R2',8,cell)
        self.assertTrue(v.grant('R1',6,cell))

    def test_starting_cell_remains_locked_until_owner_releases(self):
        v=CellVoter(); cell=(3,4)
        v.register_start('R1',cell);v.register_start('R5',cell)
        v.release('R5',0,cell)
        self.assertFalse(v.grant('R2',1,cell))
        v.release('R1',0,cell)
        v.register_start('R1',cell)
        self.assertTrue(v.grant('R2',1,cell))
        self.assertFalse(v.grant('R2',1,(3,5)))

    def test_actual_voter_quorum_intersection_under_contention(self):
        for n,f in ((5,1),(7,2),(10,3)):
            voters=[CellVoter() for _ in range(n-f)]
            cell=(2,2); q=n-f
            first=sum(v.grant('R1',1,cell) for v in voters)
            second=sum(v.grant('R2',1,cell) for v in voters)+f
            self.assertEqual(first,q)
            self.assertLess(second,q)
            for v in voters:v.release('R1',1,cell)
            self.assertEqual(sum(v.grant('R2',2,cell) for v in voters),q)

    def test_actual_yield_and_retry_in_end_to_end_sweep(self):
        outcomes=[self.run_case(seed=s,k=7,f=2,length=9,breadth=9)[-1] for s in range(10)]
        self.assertTrue(all(o['success'] for o in outcomes))
        self.assertGreater(sum(o['yield_moves'] for o in outcomes),0)
        self.assertGreater(sum(o['replans'] for o in outcomes),0)

    def test_invalid_config(self):
        with self.assertRaises(ValueError):run_integrated_case_d(k=5,f=2)
        with self.assertRaises(ValueError):run_integrated_case_d(k=4,f=1)


if __name__=='__main__': unittest.main()
