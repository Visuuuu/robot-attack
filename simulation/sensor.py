class TargetSensor:
    def __init__(self, target):
        self.target = target

    def scan(self, robot):
        row, col = robot.get_position()
        target_row, target_col = self.target.get_position()
        distance = abs(row - target_row) + abs(col - target_col)

        if distance == 1:
            return (target_row, target_col)

        return None
