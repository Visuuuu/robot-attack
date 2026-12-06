class SimulationEngine:

    def __init__(self):
        self.current_time = 0
        self.events = []
        self.event_number = 0

        self.messaging = None

        self.grid = None
        self.target = None

        # Physical environment state
        self.occupied_cells = {}
        self.moving_robots = []

    def set_messaging(self, messaging):
        self.messaging = messaging

    def set_environment(self, grid, target):
        self.grid = grid
        self.target = target

    def register_robot(self, robot):

        position = robot.get_position()

        if self.grid is None or self.target is None:
            raise ValueError("Environment is not configured")

        row, col = position

        if not self.grid.is_valid_position(row, col):
            raise ValueError("Robot is outside the grid")

        if position == self.target.get_position():
            raise ValueError("Robot cannot start on target")

        if position in self.occupied_cells:
            raise ValueError("Cell already occupied")

        self.occupied_cells[position] = robot.robot_id

    def schedule_event(self, delay, event_type, description):

        if delay < 0:
            raise ValueError("Delay cannot be negative")

        event_time = self.current_time + delay

        self.event_number += 1

        event = (
            event_time,
            self.event_number,
            event_type,
            description
        )

        self.events.append(event)
        return self.event_number

    def cancel_event(self, event_id):
        """Cancel a pending timer by its opaque ID (simulation infrastructure)."""
        self.events = [event for event in self.events if event[1] != event_id]

    def process_next_event(self):

        if len(self.events) == 0:
            return None

        next_event = self.events[0]

        for event in self.events:
            if event < next_event:
                next_event = event

        self.events.remove(next_event)
        self.current_time = next_event[0]

        return next_event

    def request_move(self, robot, new_row, new_col):

        if self.grid is None or self.target is None:
            raise ValueError("Environment is not configured")

        old_position = robot.get_position()
        new_position = (new_row, new_col)

        if robot.robot_id in self.moving_robots:
            raise ValueError("Robot is already moving")

        if self.occupied_cells.get(old_position) != robot.robot_id:
            raise ValueError("Robot position is not registered")

        if not self.grid.is_valid_position(new_row, new_col):
            raise ValueError("Destination outside grid")

        old_row, old_col = old_position

        distance = abs(new_row - old_row)
        distance += abs(new_col - old_col)

        if distance != 1:
            raise ValueError("Robot must move one neighboring cell")

        if new_position == self.target.get_position():
            raise ValueError("Cannot move onto target")

        if new_position in self.occupied_cells:
            raise ValueError("Destination already occupied")

        # Mark destination as reserved during movement
        self.occupied_cells[new_position] = robot.robot_id
        self.moving_robots.append(robot.robot_id)

        move_data = {
            "robot": robot,
            "from": old_position,
            "to": new_position
        }

        self.schedule_event(
            1,
            "MOVE_COMPLETED",
            move_data
        )

    def complete_movement(self, move_data):

        robot = move_data["robot"]
        old_position = move_data["from"]
        new_position = move_data["to"]

        del self.occupied_cells[old_position]
        self.moving_robots.remove(robot.robot_id)

        # Notify the robot that its movement finished
        robot.complete_move(
            new_position[0],
            new_position[1]
        )

    def run(self):

        print("\nSIMULATION EVENTS")
        print("-----------------------")

        while True:
            # Optional experiment endpoint: observes completed physical states
            # and protocol decisions; never sends information to robots.
            if getattr(self, 'stop_when', None) is not None and self.stop_when():
                break
            if not self.events:
                break
            event = self.process_next_event()

            event_type = event[2]
            event_data = event[3]

            print("Time:", event[0])
            print("Event:", event_type)

            if event_type == "MESSAGE_DELIVERY":

                if self.messaging is None:
                    raise ValueError("Messaging is not configured")

                self.messaging.deliver_message(event_data)

            elif event_type == "MOVE_COMPLETED":

                self.complete_movement(event_data)

            else:
                print("Details:", event_data)

            print("-----------------------")

        print("Simulation finished.")
