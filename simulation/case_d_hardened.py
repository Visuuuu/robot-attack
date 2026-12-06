from simulation.case_d_robot import CaseDDefender


class HardenedCaseDDefender(CaseDDefender):
    """Input-validation layer for the restricted Case D protocol.

    Assumption: the transport supplies authentic sender identities.
    This class does NOT implement signatures or full Byzantine consensus.
    """

    def __init__(self, robot_id, row, col):
        super().__init__(robot_id, row, col)
        self.rejected_messages = 0

    def receive_message(self, message):
        if not isinstance(message, dict):
            self.rejected_messages += 1
            return

        sender = message.get("sender")
        kind = message.get("type")
        content = message.get("content")

        if not isinstance(content, dict):
            self.rejected_messages += 1
            return
        if kind == "CASE_D_RETRY":
            if (sender != self.robot_id or type(content.get("generation")) is not int
                    or type(content.get("clock")) is not int):
                self.rejected_messages += 1
                return
            super().receive_message(message)
            return
        if sender not in self.peers:
            self.rejected_messages += 1
            return

        clock = content.get("clock")
        if type(clock) is not int or clock < 0:
            self.rejected_messages += 1
            return

        if kind in ("TARGET_CLAIM", "START_POSITION"):
            position = content.get("position")
            if not self.valid_position(position):
                self.rejected_messages += 1
                return

        elif kind == "CELL_REQUEST":
            cell = content.get("cell")
            if not self.valid_position(cell):
                self.rejected_messages += 1
                return
            if type(content.get("stamp")) is not int:
                self.rejected_messages += 1
                return
            if type(content.get("number")) is not int:
                self.rejected_messages += 1
                return

        elif kind in ("CELL_GRANT", "CELL_CANCEL"):
            if type(content.get("number")) is not int:
                self.rejected_messages += 1
                return

        elif kind == "POSITION_UPDATE":
            if not self.valid_position(content.get("cell")):
                self.rejected_messages += 1
                return
        else:
            self.rejected_messages += 1
            return

        super().receive_message(message)

    def valid_position(self, position):
        if not isinstance(position, (tuple, list)):
            return False
        if len(position) != 2:
            return False
        row, col = position
        if type(row) is not int or type(col) is not int:
            return False
        if self.grid is None:
            return False
        return self.grid.is_valid_position(row, col)
