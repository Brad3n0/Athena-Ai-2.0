import unittest
from athena.wake_health import StreamHealth


class WakeStreamHealthTests(unittest.TestCase):
    def test_stalled_callbacks_reconnect(self):
        health = StreamHealth(0)
        self.assertEqual(health.reason(2.9), "")
        self.assertIn("stopped", health.reason(3))

    def test_silent_stream_recovers_without_manual_test(self):
        health = StreamHealth(0)
        for second in range(1, 16):
            health.frame(second, .00001, .000001)
        self.assertIn("near-zero", health.reason(15))

    def test_working_microphone_stays_open(self):
        health = StreamHealth(0)
        for second in range(1, 120):
            health.frame(second, .02, .004)
            self.assertEqual(health.reason(second), "")

    def test_quiet_room_retry_is_rate_limited(self):
        health = StreamHealth(15, last_retry=15)
        for second in range(16, 75):
            health.frame(second, 0, 0)
            self.assertEqual(health.reason(second), "")
        health.frame(75, 0, 0)
        self.assertIn("near-zero", health.reason(75))
