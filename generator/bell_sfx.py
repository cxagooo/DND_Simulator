"""Render the 7.6-second courtyard Foley cue to .local/bell_sfx.wav.

All times are final picture seconds. Only seeded noise, impact responses and
the vibration modes of one bronze shell are used. Run with Python and NumPy.
"""
from pathlib import Path
import wave

import numpy as np

RATE = 48_000
SHOTS = int(7.60 * RATE)
DEST = Path(__file__).resolve().parents[1] / ".local" / "bell_sfx.wav"


def timebase(seconds):
    return np.arange(round(seconds * RATE)) / RATE


def rise(t, seconds):
    """Cosine splice, including both endpoints."""
    return np.sin(np.clip(t / seconds, 0, 1) * (np.pi / 2)) ** 2


def noise(rng, count, lo, hi):
    """Band-limited random pressure fluctuations at unit RMS."""
    size = 1 << max(8, (count - 1).bit_length())
    hz = np.fft.rfftfreq(size, 1 / RATE)
    spectrum = np.fft.rfft(rng.standard_normal(size))
    spectrum /= np.sqrt((1 + (lo / np.maximum(1, hz)) ** 6) * (1 + (hz / hi) ** 8))
    spectrum[0] = 0
    signal = np.fft.irfft(spectrum)[:count]
    return signal / max(1e-8, np.sqrt(np.mean(signal**2)))


def wander(rng, t, step):
    knots = np.arange(0, t[-1] + step, step)
    return np.interp(t, knots, rng.uniform(-1, 1, len(knots)))


class Foley:
    def __init__(self):
        self.rng = np.random.default_rng(69173)
        self.fx = np.zeros((SHOTS, 2))
        self.air = np.zeros_like(self.fx)

    def add(self, at, sound, pan=0.0):
        start = round(at * RATE)
        clip = self.fx[start:start + len(sound)]
        pan = np.broadcast_to(pan, sound.shape)[:len(clip)]
        s = sound[:len(clip)]
        clip[:, 0] += s * np.sqrt(1 - pan)
        clip[:, 1] += s * np.sqrt(1 + pan)

    def burst(self, at, amp, lo, hi, decay, pan, onset=.002):
        t = timebase(max(.024, 6 * decay))
        env = rise(t, onset) * np.exp(-t / decay) * rise(t[-1] - t, .006)
        self.add(at, amp * env * noise(self.rng, len(t), lo, hi), pan)

    def pressure(self, at, power, pan):
        # Short, dropping pressure wave followed by incoherent low rubble.
        t = timebase(.85)
        phase = 2 * np.pi * (43 * t + 78 * .038 * (1 - np.exp(-t / .038)))
        self.add(at, power * np.sin(phase) * rise(t, .006) * np.exp(-t / .119), pan)
        self.burst(at, power * .48, 39, 152, .19, pan, .009)

    def courtyard(self):
        t = timebase(7.6)
        # A brook to the left, soft wind in foliage on both sides.
        for channel in range(2):
            water = .013 if channel == 0 else .008
            for lo, hi, amp, step in [(65, 320, .009, .54), (305, 1820, water, .14),
                                      (1650, 5450, .0045, .19)]:
                self.air[:, channel] += (amp * noise(self.rng, len(t), lo, hi)
                                         * (1 + .32 * wander(self.rng, t, step)))
        for start in self.rng.uniform(0, 7.59, 67):
            self.burst(start, .004, 690, 2470, .041, self.rng.uniform(-.94, -.3), .009)

    def flight(self):
        # Air drawn inward, then displaced towards the chapel. Sweep noise
        # through overlapping bands so the charge never resolves into a note.
        t = timebase(.57)
        envelope = rise(t, .50) ** .8 * rise(t[-1] - t, .105)
        for i, (lo, hi) in enumerate([(54, 125), (90, 268), (180, 615), (395, 1390),
                                      (830, 2720), (1780, 4520)]):
            weight = np.exp(-((t - .08 - .077 * i) / .139) ** 2)
            self.add(.42, (.066 - .009 * i) * noise(self.rng, len(t), lo, hi)
                     * envelope * weight, -.11 + .53 * np.sin(9 * t + i))
        self.burst(.42, .075, 47, 150, .58, -.07, .43)
        self.pressure(.90, .174, -.044)
        self.burst(.90, .069, 238, 2800, .107, -.12)
        t = timebase(1.03)
        pan = np.linspace(-.19, .20, len(t))
        flutter = 1 + .36 * wander(self.rng, t, .029)
        for lo, hi, amp in [(64, 315, .076), (257, 1470, .037), (1270, 4910, .014)]:
            env = rise(t, .072) * rise(t[-1] - t, .109) * (.56 + .44 * np.exp(-t / .26))
            self.add(.90, amp * flutter * env * noise(self.rng, len(t), lo, hi), pan)
        for start in self.rng.uniform(.95, 1.82, 36):
            self.burst(start, .014, 1230, 4490, self.rng.uniform(.008, .028), -.2 + .4 * (start - .95))

    def bronze(self, at, force, pan):
        # Fixed, inharmonic shell modes. Each splits into a close pair due to
        # casting asymmetry. Stone contact damps the freely suspended shell.
        t = timebase(7.60 - at)
        contact = np.maximum(0, t + at - 3.03)
        modes = [
            # centre Hz, relative amplitude, amplitude e-folding time
            (83.7, .088, 3.23), (169.2, .126, 2.87), (202.6, .073, 2.32),
            (254.4, .045, 1.91), (341.2, .107, 2.21), (452.8, .039, 1.47),
            (573.6, .049, 1.68), (757.1, .041, 1.39), (937.4, .032, 1.05),
            (1243.3, .021, .87), (1531.5, .017, .60), (1925.6, .014, .52),
            (2287.0, .011, .34), (3071.4, .006, .18),
        ]
        bell = np.zeros_like(t)
        for freq, level, decay in modes:
            phase = self.rng.uniform(0, 2*np.pi)
            split = .51 + .0021 * freq
            start = .004 + 1.2 / freq
            env = rise(t, start) * np.exp(-t / decay - contact * .48)
            ring = np.sin(2*np.pi*freq*t + phase)
            ring += .36 * np.sin(2*np.pi*(freq + split)*t + 1.61*phase)
            bell += level * env * ring
        self.add(at, bell * force, pan)
        self.burst(at, .11 * force, 280, 2850, .051, pan)

    def blast(self):
        self.pressure(1.85, .39, .04)
        self.burst(1.85, .13, 170, 1550, .126, .10)
        self.burst(1.85, .061, 1400, 4780, .073, .06)
        self.bronze(1.85, 1.15, .105)
        for side in [-.53, .62]:
            self.burst(1.86, .068, 83, 476, .34, side, .024)
            self.burst(1.87, .032, 565, 3230, .234, side, .041)
        for start in self.rng.uniform(1.90, 2.63, 31):
            self.burst(start, .026, 1180, 4480, .017, self.rng.uniform(-.39, .49))

    def splinter(self):
        self.burst(2.39, .063, 390, 816, .149, .16, .086)
        self.burst(2.48, .19, 127, 634, .072, .10)
        self.burst(2.48, .16, 920, 4230, .037, .13, .0013)
        for dt, level in [(.018,.097), (.061,.078), (.082,.071), (.164,.047), (.24,.024)]:
            self.burst(2.48 + dt, level, 468, 2570, .027, self.rng.uniform(-.25, .37))
        for start in self.rng.uniform(2.50, 2.82, 24):
            self.burst(start, .023, 1640, 5340, .009, self.rng.uniform(-.4, .43))
        self.burst(2.64, .068, 80, 610, .31, .15, .31)

    def stone(self):
        # The same bell body hits the plinth and three stair edges.
        for at, power, ring, pan in [(3.03,.89,.47,.09), (3.90,1.0,.72,.045),
                                     (4.22,.61,.41,-.02), (4.52,.42,.29,-.058)]:
            self.pressure(at, .383 * power, pan)
            self.bronze(at, ring, pan)
            self.burst(at, .136 * power, 139, 650, .104, pan)
            self.burst(at, .089 * power, 740, 4260, .061, pan)
            for _ in range(17):
                dt = self.rng.uniform(.039, .387)
                self.burst(at + dt, power * self.rng.uniform(.016,.047),
                           570, self.rng.uniform(1480, 4430), .022,
                           self.rng.uniform(-.58, .58))
        # Friction before the edge gives way, then intermittent gravel.
        self.burst(3.34, .062, 75, 493, .54, .051, .46)
        self.burst(3.57, .029, 506, 1890, .26, .17, .18)
        for start in self.rng.uniform(4.57, 6.91, 40):
            p = self.rng.uniform(-.71,.75)
            amp = self.rng.uniform(.021, .058) * np.exp(-(start - 4.57) / 1.36)
            self.burst(start, amp, 490, 2370, .021, p)
            self.burst(start + self.rng.uniform(.04, .107), amp * .43, 997, 3370, .013, p)

    def render(self):
        self.courtyard()
        self.flight()
        self.blast()
        self.splinter()
        self.stone()
        # Recessed courtyard: discrete early stone reflections plus a diffuse
        # tail which loses treble rapidly. Apply only to the foreground.
        t = timebase(2.46)
        size = 1 << (len(t) + SHOTS - 1).bit_length()
        dry = np.fft.rfft(self.fx.mean(axis=1), size)
        for ch in range(2):
            ir = np.zeros_like(t)
            for lo, hi, decay, level in [(89, 1270, .407, .083), (1070, 5050, .226, .079)]:
                tail = noise(self.rng, len(t), lo, hi) * rise(t-.044,.045) * np.exp(-t/decay)
                ir += tail * level / np.sqrt(tail @ tail)
            for dt, scale in [(.027,.16), (.048,-.118), (.082,.077), (.129,.052)]:
                ir[round(RATE*(dt+self.rng.uniform(-.006,.006)))] += scale
            self.fx[:, ch] += np.fft.irfft(dry * np.fft.rfft(ir, size), size)[:SHOTS]
        track = self.fx + self.air
        track *= (rise(timebase(7.6), .048) * rise(timebase(7.6)[::-1], .327))[:, None]
        # Stereo-linked broad gain reduction around the largest transients.
        peaks = np.max(np.abs(track.reshape(-1, 480, 2)), axis=(1, 2))
        window = np.hanning(17)
        boost = np.convolve(np.maximum(peaks, .53), window/window.sum(), "same")
        gain = (.53 / np.maximum(boost, .53)) ** .69
        track *= np.interp(np.arange(SHOTS), 480*np.arange(len(gain))+240, gain)[:, None]
        track = np.tanh(track * 1.09)
        return track * (.80 / np.max(np.abs(track)))


if __name__ == "__main__":
    audio = Foley().render()
    assert audio.shape == (SHOTS, 2) and np.isfinite(audio).all()
    assert np.max(np.abs(audio)) < .86
    DEST.parent.mkdir(exist_ok=True)
    with wave.open(str(DEST), "wb") as out:
        out.setparams((2, 2, RATE, SHOTS, "NONE", "not compressed"))
        out.writeframes(np.rint(audio * 32767).astype("<i2").tobytes())
    print(f"{DEST}: {SHOTS} stereo frames at {RATE} Hz")
