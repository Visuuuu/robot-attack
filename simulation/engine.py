class SimulationEngine:

    def __init__(self):
        self.current_time = 0
        self.events = []
        self.event_number = 0
        self.messaging = None

    def set_messaging(self, messaging):
        self.messaging = messaging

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

    def run(self):

        print("\nSIMULATION EVENTS")
        print("-----------------------")

        while len(self.events) > 0:

            event = self.process_next_event()

            event_type = event[2]
            event_data = event[3]

            print("Time:", event[0])
            print("Event:", event_type)

            if event_type == "MESSAGE_DELIVERY":
                if self.messaging is None:
                    raise ValueError("Messaging is not configured")

                self.messaging.deliver_message(event_data)
            else:
                print("Details:", event_data)

            print("-----------------------")

        print("Simulation finished.")
