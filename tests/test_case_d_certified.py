"""Adversarial and protocol-only safety tests for the advanced Case D mode."""
import contextlib
import io
import unittest
from case_d_certified import run_certified_case_d
from simulation.case_d_agreement import CertifiedVoteState
from simulation.case_d_safety import HonestCellVoter, has_quorum_certificate, defense_feasibility
from simulation.authenticated_fault_messaging import AuthenticatedFaultMessaging
from simulation.engine import SimulationEngine
from simulation.grid import Grid


class CertifiedCaseDTests(unittest.TestCase):
    def test_restricted_case_d_certifies_with_silent_malicious_votes(self):
        for dimensions in [(7,7), (9,9), (8,10), (11,7)]:
            for seed in range(12):
                with self.subTest(dimensions=dimensions,seed=seed):
                    with contextlib.redirect_stdout(io.StringIO()):
                        robots, _, _, result = run_certified_case_d(seed=seed,
                            length=dimensions[0],breadth=dimensions[1])
                    self.assertTrue(result["surrounded"])
                    self.assertTrue(result["agreement"])
                    self.assertTrue(result["certified"])
                    self.assertEqual(result["quorum"], 4)
                    self.assertEqual(result["move_denials"], 0)
                    self.assertEqual(result["stalled"], 0)
                    self.assertEqual(len({r.accepted_target for r in robots}),1)

    def test_conflicting_quorums_impossible_with_single_vote_per_honest_robot(self):
        # n=5, f=1; R5 can vote for both values, but honest members vote once.
        members = [f"R{i}" for i in range(1,6)]
        state = CertifiedVoteState("R1",members,1)
        self.assertTrue(state.local_vote("PREPARE",(4,4)))
        self.assertFalse(state.local_vote("PREPARE",(2,2)))
        for peer in ("R2","R3","R4"):
            self.assertTrue(state.ingest(peer,"PREPARE",(4,4),"target",0))
        self.assertTrue(state.local_vote("COMMIT",(4,4)))
        for peer in ("R2","R3","R4"):
            self.assertTrue(state.ingest(peer,"COMMIT",(4,4),"target",0))
        self.assertEqual(state.decision,(4,4))
        self.assertEqual(len(state.decision_certificate),4)
        self.assertFalse(state.ingest("R2","COMMIT",(2,2),"target",0))
        self.assertEqual(state.equivocations,1)
        self.assertEqual(state.decision,(4,4))

    def test_duplicate_and_out_of_order_votes_are_safe(self):
        members=[f"R{i}" for i in range(1,5)]
        s=CertifiedVoteState("R1",members,1)
        self.assertTrue(s.ingest("R2","COMMIT",(3,3),"target",0))
        self.assertFalse(s.ingest("R2","COMMIT",(3,3),"target",0))
        self.assertIsNone(s.decision)
        self.assertTrue(s.local_vote("PREPARE",(3,3)))
        for peer in ("R2","R3"):
            s.ingest(peer,"PREPARE",(3,3),"target",0)
        self.assertTrue(s.local_vote("COMMIT",(3,3)))
        s.ingest("R3","COMMIT",(3,3),"target",0)
        self.assertEqual(s.decision,(3,3))

    def test_fault_bound_and_quorum_sizes(self):
        for n,f in [(4,1),(5,1),(7,2),(10,3)]:
            s=CertifiedVoteState("R1",[f"R{i}" for i in range(1,n+1)],f)
            self.assertEqual(s.quorum,n-f)
        with self.assertRaises(ValueError):
            CertifiedVoteState("R1",["R1","R2","R3"],1)

    def test_protocol_only_cell_exclusion_without_engine(self):
        members=[f"R{i}" for i in range(1,6)]
        voters={name: HonestCellVoter(name) for name in members[:4]}
        a=[]
        b=[]
        for voter, obj in voters.items():
            if obj.grant((3,4),"R1",11):
                a.append((voter,"R1",11,(3,4)))
            if obj.grant((3,4),"R2",12):
                b.append((voter,"R2",12,(3,4)))
        b.append(("R5","R2",12,(3,4)))  # a Byzantine vote
        self.assertTrue(has_quorum_certificate(a,members,1,"R1",11,(3,4)))
        self.assertFalse(has_quorum_certificate(b,members,1,"R2",12,(3,4)))
        self.assertEqual(sum(v.conflicts_blocked for v in voters.values()),4)
        # Once cancelled, ownership may change (a new, non-overlapping epoch).
        for obj in voters.values():
            obj.cancel((3,4),"R1",11)
        self.assertTrue(all(obj.grant((3,4),"R2",12) for obj in voters.values()))

    def test_authenticated_transport_keeps_sender_identity_during_faults(self):
        engine=SimulationEngine()
        network=AuthenticatedFaultMessaging(engine)
        class Dummy:
            def __init__(self,ident): self.robot_id=ident
        good=Dummy("R1")
        fake=Dummy("R1")
        network.register_robot(good)
        with self.assertRaises(PermissionError):
            network.send_message(fake,"R1","CELL_GRANT",{"clock":1})
        network.drop_types.add("CELL_GRANT")
        network.send_message(good,"R1","CELL_GRANT",{"clock":1})
        self.assertEqual(network.dropped,1)

    def test_restricted_adversarial_message_faults(self):
        scenarios = [
            {"duplicate_types": ["TARGET_CLAIM", "BFT_PREPARE", "BFT_COMMIT", "CELL_GRANT"]},
            {"extra_delays": {"TARGET_CLAIM": 0.06, "BFT_PREPARE": 0.07, "BFT_COMMIT": 0.04}},
            {"crashed": ["R5"]},
        ]
        for faults in scenarios:
            with self.subTest(faults=faults):
                with contextlib.redirect_stdout(io.StringIO()):
                    _,_,_,result=run_certified_case_d(faults=faults)
                self.assertTrue(result["agreement"])
                self.assertTrue(result["certified"])
                self.assertTrue(result["surrounded"])
                self.assertEqual(result["stalled"],0)

    def test_assignment_quorum_voting_on_conflicting_plans(self):
        # Reusable certified assignment record. This is a protocol unit test,
        # not yet connected to route decisions in the restricted Case D demo.
        members=[f"R{i}" for i in range(1,6)]
        plan=(('R1',3,4),('R2',4,5),('R3',5,4),('R4',4,3))
        invalid_plan=(('R1',3,4),('R2',3,4),('R3',5,4),('R4',4,3))
        voter=CertifiedVoteState('R1',members,1,topic='assignment')
        self.assertIsNone(voter.normalized(invalid_plan))
        self.assertTrue(voter.local_vote('PREPARE',plan))
        for peer in ('R2','R3','R4'):
            voter.ingest(peer,'PREPARE',plan,'assignment',0)
        self.assertTrue(voter.local_vote('COMMIT',plan))
        for peer in ('R2','R3','R4'):
            voter.ingest(peer,'COMMIT',plan,'assignment',0)
        self.assertEqual(voter.decision,voter.normalized(plan))
        self.assertFalse(voter.local_vote('PREPARE',(('R1',2,2),)))

    def test_not_enough_honest_robots_is_impossible(self):
        grid=Grid(7,7)
        report=defense_feasibility(grid,(4,4),3,4,1)
        self.assertFalse(report["sufficient_honest_robots"])
        self.assertTrue(report["byzantine_membership_bound"])
        self.assertFalse(report["early_intrusion_guaranteed_preventable"])


if __name__ == "__main__": unittest.main()
