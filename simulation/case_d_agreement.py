"""A fixed-membership, authenticated two-phase Byzantine quorum certificate.

This is NOT general PBFT: no leader election, view change, or agreement under
unbounded asynchrony.  The important safety invariant is that honest members
send at most one PREPARE and one COMMIT for a given topic/epoch, with quorum
n-f, where n >= 3f+1.  Two quorums intersect in more than f members.
"""
from collections import defaultdict


class CertifiedVoteState:
    def __init__(self, own_id, members, max_byzantine, topic="target", epoch=0):
        self.members = frozenset(members)
        if own_id not in self.members or len(self.members) < 3 * max_byzantine + 1:
            raise ValueError("Invalid membership or Byzantine fault bound")
        self.own_id = own_id
        self.f = max_byzantine
        self.quorum = len(self.members) - max_byzantine
        self.topic = topic
        self.epoch = epoch
        self.prepared = {}  # sender -> value
        self.committed = {}  # sender -> value
        self.local_prepare = None
        self.local_commit = None
        self.decision = None
        self.decision_certificate = None
        self.equivocations = 0
        self.rejected = 0

    @staticmethod
    def normalized(value):
        """Coordinates or canonical immutable assignment tuples only."""
        if isinstance(value, (list, tuple)) and len(value) == 2 and all(type(x) is int for x in value):
            return tuple(value)
        if isinstance(value, (list, tuple)) and value and all(
            isinstance(item, (list, tuple)) and len(item) == 3
            and isinstance(item[0], str) and all(type(x) is int for x in item[1:])
            for item in value
        ):
            result = tuple(sorted(tuple(item) for item in value))
            if len({item[0] for item in result}) != len(result):
                return None
            if len({item[1:] for item in result}) != len(result):
                return None
            return result
        return None

    def local_vote(self, phase, value):
        val = self.normalized(value)
        if val is None:
            return False
        if phase == "PREPARE":
            if self.local_prepare is not None:
                return self.local_prepare == val
            self.local_prepare = val
            self.prepared[self.own_id] = val
            return True
        if phase == "COMMIT":
            if self.local_prepare != val or not self.has_quorum(self.prepared, val):
                return False
            if self.local_commit is not None:
                return self.local_commit == val
            self.local_commit = val
            self.committed[self.own_id] = val
            self._decide()
            return True
        return False

    def ingest(self, sender, phase, value, topic, epoch):
        val = self.normalized(value)
        if (sender not in self.members or sender == self.own_id or
                topic != self.topic or epoch != self.epoch or
                phase not in ("PREPARE", "COMMIT") or val is None):
            self.rejected += 1
            return False
        store = self.prepared if phase == "PREPARE" else self.committed
        old = store.get(sender)
        if old is not None:
            if old != val:
                self.equivocations += 1
            return False
        store[sender] = val
        self._decide()
        return True

    def has_quorum(self, votes, value):
        return sum(v == value for v in votes.values()) >= self.quorum

    def _decide(self):
        if self.decision is not None:
            return
        # A voter must first locally prepare/commit before accepting a certificate.
        if self.local_commit is None:
            return
        if self.has_quorum(self.committed, self.local_commit):
            self.decision = self.local_commit
            self.decision_certificate = tuple(sorted(
                name for name, value in self.committed.items()
                if value == self.decision
            ))
