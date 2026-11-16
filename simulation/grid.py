class Grid:

    def __init__(self, length, breadth):
        if length < 1 or breadth < 1:
            raise ValueError("Grid dimensions must be positive")

        self.length = length
        self.breadth = breadth

    def is_valid_position(self, row, col):

        if row < 1 or row > self.length:
            return False

        if col < 1 or col > self.breadth:
            return False

        return True

    def get_neighbors(self, row, col):

        if not self.is_valid_position(row, col):
            raise ValueError("Position is outside the grid")

        neighbors = []

        # North
        if self.is_valid_position(row - 1, col):
            neighbors.append((row - 1, col))

        # South
        if self.is_valid_position(row + 1, col):
            neighbors.append((row + 1, col))

        # West
        if self.is_valid_position(row, col - 1):
            neighbors.append((row, col - 1))

        # East
        if self.is_valid_position(row, col + 1):
            neighbors.append((row, col + 1))

        return neighbors
