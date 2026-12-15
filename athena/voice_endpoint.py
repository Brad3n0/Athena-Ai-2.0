"""Lightweight native voice endpoint; no model or network needed."""
class SpeechEndpoint:
    def __init__(self, rate):
        self.rate = rate
        self.noise = .0005
        self.spoke = False
        self.quiet = 0
        self.soft_quiet = 0
        self.speech_level = 0.0

    def frame(self, rms, samples):
        floor = max(.00035, min(.018, self.noise * 2.2))
        if not self.spoke:
            if rms > floor:
                self.spoke = True
                self.speech_level = rms
            else:
                self.noise = .97 * self.noise + .03 * rms
            return False
        # Clear silence finishes quickly. Faint residual Bluetooth/background
        # noise can hold the old energy detector open, so allow a longer but
        # bounded tail for levels far below recent speech.
        soft_floor = max(floor, min(.003, self.speech_level * .12))
        self.quiet = self.quiet + samples if rms <= floor else 0
        self.soft_quiet = self.soft_quiet + samples if rms <= soft_floor else 0
        if rms > soft_floor:
            self.speech_level = .95 * self.speech_level + .05 * rms
        return self.quiet >= self.rate * .7 or self.soft_quiet >= self.rate * 3
