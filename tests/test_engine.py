import unittest
from simulation.engine import SimulationEngine


class TestSimulationEngine(unittest.TestCase):

    def test_initial_time(self):
        engine = SimulationEngine()

        self.assertEqual(engine.current_time, 0)

    def test_schedule_event(self):
        engine = SimulationEngine()

        engine.schedule_event(1, "TEST", "Example")

        self.assertEqual(len(engine.events), 1)

    def test_event_order(self):
        engine = SimulationEngine()

        engine.schedule_event(2, "SECOND", "Later")
        engine.schedule_event(1, "FIRST", "Earlier")

        event = engine.process_next_event()

        self.assertEqual(event[2], "FIRST")
        self.assertEqual(engine.current_time, 1)

    def test_same_time_events(self):
        engine = SimulationEngine()

        engine.schedule_event(1, "FIRST", "One")
        engine.schedule_event(1, "SECOND", "Two")

        first = engine.process_next_event()
        second = engine.process_next_event()

        self.assertEqual(first[2], "FIRST")
        self.assertEqual(second[2], "SECOND")

    def test_negative_delay(self):
        engine = SimulationEngine()

        with self.assertRaises(ValueError):
            engine.schedule_event(-1, "TEST", "Invalid")

    def test_empty_event_queue(self):
        engine = SimulationEngine()

        event = engine.process_next_event()

        self.assertIsNone(event)

    def test_schedule_after_time_advances(self):
        engine = SimulationEngine()

        engine.schedule_event(2, "FIRST", "Start")
        engine.process_next_event()

        engine.schedule_event(1, "SECOND", "Later")
        event = engine.process_next_event()

        self.assertEqual(event[0], 3)


if __name__ == "__main__":
    unittest.main()
