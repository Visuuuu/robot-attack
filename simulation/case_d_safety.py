"""Protocol-only safety instrumentation; never queried by production robots.

For n>=3f+1, require n-f distinct grants (including local self-vote).
A benign voter cannot issue overlapping reservations for the same cell.
Two such quorums have >= n-2f > f common members, so at least one
honest voter would need to double-grant for a conflict to occur.
"""


class HonestCellVoter:
    def __init__(self, robot_id):
        self.robot_id = robot_id
        self.reservations = {}  # cell -> (requester, request_id)
        self.conflicts_blocked = 0

    def grant(self, cell, requester, request_id):
        cell = tuple(cell)
        proposal = (requester, request_id)
        prior = self.reservations.get(cell)
        if prior is not None and prior != proposal:
            self.conflicts_blocked += 1
            return False
        self.reservations[cell] = proposal
        return True

    def cancel(self, cell, requester, request_id):
        cell = tuple(cell)
        if self.reservations.get(cell) == (requester, request_id):
            del self.reservations[cell]
            return True
        return False


def has_quorum_certificate(grants, members, f, requester, request_id, cell):
    members = set(members)
    if len(members) < 3*f+1:
        raise ValueError("Insufficient members for Byzantine fault bound")
    # Each entry contains actual authenticated voter ID and its grant contents.
    good = {voter for voter, owner, number, destination in grants
            if voter in members and owner == requester and number == request_id
            and tuple(destination) == tuple(cell)}
    return len(good) >= len(members)-f


def defense_feasibility(grid, target, available_benign, total_members, f):
    """Offline evaluation only. Not a distributed oracle available to robots."""
    required = len(grid.get_neighbors(*target))
    return {
        "required_guard_cells": required,
        "sufficient_honest_robots": available_benign >= required,
        "byzantine_membership_bound": total_members >= 3*f+1,
        "early_intrusion_guaranteed_preventable": False,
        "note": "Geometry and team size are necessary, not sufficient for timely physical defense",
    }
