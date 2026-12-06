import contextlib, io, unittest
from case_d_integrated import run_integrated_case_d, AuditedEngine, BoundedLossNetwork
from case_abc_configurable import run_configurable_case
from simulation.course_extensions import CourseDefender, wait_cycle
from simulation.grid import Grid
from simulation.target import Target
from simulation.sensor import TargetSensor
from api.main import app
from fastapi.testclient import TestClient

class CourseExtensionTests(unittest.TestCase):
    def quiet(self, fn, *args, **kw):
        with contextlib.redirect_stdout(io.StringIO()):return fn(*args,**kw)

    def test_ack_loss_and_primary_rotation(self):
        for fault in ('course','course_loss'):
            robots,_,_,out=self.quiet(run_integrated_case_d,fault=fault)
            self.assertTrue(out['success'],out)
            self.assertTrue(out['protocol_safety'],out)
            self.assertGreater(out['view_changes'],0)
            self.assertGreater(out['acks'],0)
            self.assertTrue(all(r.plan_ballot.epoch==0 and r.plan_ballot.decision==robots[0].plan_ballot.decision for r in robots))
            if fault=='course_loss': self.assertGreater(out['dropped'],0)

    def test_rotation_multiple_faulty_primaries(self):
        _,_,_,out=self.quiet(run_integrated_case_d,k=7,f=2,length=9,breadth=9,fault='course')
        self.assertTrue(out['success'],out);self.assertGreaterEqual(out['view_changes'],10)
        self.assertTrue(out['protocol_safety'])

    def test_checkpoint_restart_preserves_agreement_and_ownership(self):
        robots,_,_,out=self.quiet(run_integrated_case_d,fault='course_restart')
        self.assertTrue(out['success'],out);self.assertEqual(out['checkpoint_restarts'],1)
        self.assertTrue(out['protocol_safety']);self.assertEqual(robots[0].status,'COMPLETED')
        self.assertIsNotNone(robots[0].plan_ballot.decision_certificate)

    def test_cycle_detection_and_safe_yield(self):
        self.assertEqual(wait_cycle({'R1':'R2','R2':'R3','R3':'R1'},'R1'),('R1','R2','R3'))
        self.assertEqual(wait_cycle({'R1':'R2','R2':None},'R1'),())
        self.assertEqual(wait_cycle({'R1':'R2','R2':'R3','R3':'R2'},'R1'),())
        grid=Grid(7,7);target=Target(4,4);engine=AuditedEngine();engine.set_environment(grid,target)
        net=BoundedLossNetwork(engine);engine.set_messaging(net)
        robots=[CourseDefender('R1',3,4,0),CourseDefender('R2',4,3,0)]
        for r in robots:engine.register_robot(r);net.register_robot(r)
        for r in robots:r.setup(engine,net,[x.robot_id for x in robots if x!=r],grid,TargetSensor(target))
        r=robots[1];r.status='WAITING';r.plan={'R1':(4,3),'R2':(3,4)};r.assigned_position=(3,4)
        r.positions={'R1':(0,(3,4)),'R2':(0,(4,3))};r.target_position=(4,4)
        r.dependencies={'R1':(1,'R2'),'R2':(1,'R1')}
        held=r.held;r.detect_cycle()
        self.assertEqual(r.cycle_yields,1);self.assertIsNotNone(r.yield_cell)
        self.assertEqual(r.held,held);self.assertEqual(r.get_position(),(4,3))

    def test_generalized_cases(self):
        for case in 'ABC':
            _,_,_,_,out=self.quiet(run_configurable_case,case,length=8,breadth=10,k=6)
            self.assertTrue(out['success'],out);self.assertTrue(out['protocol_safety'])
            self.assertEqual(len(out['positions']),6)

    def test_configurable_api(self):
        client=TestClient(app)
        data=client.get('/api/simulations/A?configurable=true&robots=6&rows=8&cols=10').json()
        self.assertTrue(data['success'],data);self.assertEqual(data['grid'],{'rows':8,'cols':10})
        data=client.get('/api/simulations/D2?fault=course_restart').json()
        self.assertTrue(data['success'],data);self.assertEqual(data['metrics']['checkpoint_restarts'],1)

if __name__=='__main__':unittest.main()
