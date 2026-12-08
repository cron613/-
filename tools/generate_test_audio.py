"""Generate quiet, original diagnostic sounds; never substitutes story assets."""
from pathlib import Path
import math
import struct
import wave


def generate(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    rate = 22050
    sounds = {'tone': (0.7, [330]), 'bell': (1.8, [392, 784, 1176]),
              'bed_a': (4.0, [110, 165]), 'bed_b': (4.0, [146.75, 220.125]),
              'voice': (2.0, [260, 390])}
    for name, (duration, freqs) in sounds.items():
        data = bytearray()
        for i in range(int(rate * duration)):
            t = i / rate
            env = min(1, t / 0.025, (duration - t) / 0.08)
            if name == 'bell':
                env *= math.exp(-2.7 * t)
            v = 0.14 * max(0, env) * sum(math.sin(2 * math.pi * f * t) for f in freqs) / len(freqs)
            sample = int(v * 32767)
            data.extend(struct.pack('<hh', sample, sample))
        with wave.open(str(root / (name + '.wav')), 'wb') as f:
            f.setnchannels(2)
            f.setsampwidth(2)
            f.setframerate(rate)
            f.writeframes(data)


if __name__ == '__main__':
    generate(Path(__file__).resolve().parents[1] / 'game' / 'audio' / 'cue_test')
