"""Watch a native microphone for stalled callbacks or an effectively silent stream.

Only levels and times are retained. Never switch to another microphone without
the user's choice. Quiet-room retries are rate limited to avoid Bluetooth churn.
"""
class StreamHealth:
    def __init__(self, now, last_retry=-1e9):
        self.opened = now
        self.last_frame = now
        self.last_signal = now
        self.last_retry = last_retry

    def frame(self, now, peak, rms):
        self.last_frame = now
        if peak >= .0001 and rms >= .00001:
            self.last_signal = now

    def reason(self, now):
        if now - self.last_frame >= 3:
            return "Microphone stopped delivering audio"
        if now - self.last_signal >= 15 and now - self.last_retry >= 60:
            return "Microphone is delivering near-zero audio"
        return ""
