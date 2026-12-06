"""Enhanced Case D defender with sensor-evidence-gated Byzantine certificates."""
from simulation.case_d_hardened import HardenedCaseDDefender
from simulation.case_d_agreement import CertifiedVoteState


class CertifiedCaseDDefender(HardenedCaseDDefender):
    def __init__(self, robot_id, row, col, max_byzantine=1):
        super().__init__(robot_id, row, col)
        self.max_byzantine = max_byzantine
        self.target_ballot = None
        self.certified_target = None
        self.prepare_messages_sent = 0
        self.commit_messages_sent = 0

    def configure_defense(self, engine, messaging, peers, grid, sensor):
        super().configure_defense(engine, messaging, peers, grid, sensor)
        self.target_ballot = CertifiedVoteState(
            self.robot_id, [self.robot_id, *peers], self.max_byzantine)

    def check_quorum(self):
        """Only vote after f+1 authenticated independent sensor claims.

        Under at most f Byzantines, at least one of those claims is honest;
        honest robots only broadcast claims obtained from adjacency sensors.
        """
        if self.target_ballot is None or self.accepted_target is not None:
            return
        values = sorted(set(self.claims.values()))
        for target in values:
            if sum(x == target for x in self.claims.values()) >= self.max_byzantine + 1:
                if self.target_ballot.local_vote("PREPARE", target):
                    if self.prepare_messages_sent == 0:
                        self.prepare_messages_sent += 1
                        self.broadcast("BFT_PREPARE", {"topic": "target", "epoch": 0, "value": target})
                break
        self._advance_ballot()

    def _advance_ballot(self):
        ballot = self.target_ballot
        if ballot is None or ballot.local_prepare is None:
            return
        value = ballot.local_prepare
        if ballot.local_commit is None and ballot.has_quorum(ballot.prepared, value):
            if ballot.local_vote("COMMIT", value):
                self.commit_messages_sent += 1
                self.broadcast("BFT_COMMIT", {"topic": "target", "epoch": 0, "value": value})
        if ballot.decision is not None and self.accepted_target is None:
            self.accepted_target = ballot.decision
            self.certified_target = (ballot.decision, ballot.decision_certificate)
            self.set_target_position(*ballot.decision)
            self.status = "GUARDING" if self.sensed_target == ballot.decision else "TARGET_KNOWN"

    def receive_message(self, message):
        if isinstance(message, dict) and message.get("type") in ("BFT_PREPARE", "BFT_COMMIT"):
            content = message.get("content")
            sender = message.get("sender")
            if not isinstance(content, dict) or self.target_ballot is None:
                self.rejected_messages += 1
                return
            if type(content.get("clock")) is not int or content["clock"] < 0:
                self.rejected_messages += 1
                return
            if not self.valid_position(content.get("value")):
                self.rejected_messages += 1
                return
            phase = message["type"].removeprefix("BFT_")
            accepted = self.target_ballot.ingest(sender, phase, content["value"],
                content.get("topic"), content.get("epoch"))
            if not accepted:
                return
            self.clock = max(self.clock, content["clock"]) + 1
            self._advance_ballot()
            return
        super().receive_message(message)
