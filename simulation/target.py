class Target:

    def __init__(self, row, col):
        self.row = row
        self.col = col

    def get_position(self):
        return (self.row, self.col)

    def get_surrounding_positions(self, grid):

        positions = grid.get_neighbors(self.row, self.col)

        return positions
