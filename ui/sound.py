"""Procedural lightweight chess sound synthesizer with safe headless fallback."""

import io
import math
import struct
import wave

import pygame as p


def _build_wav_bytes(tones: list[tuple[float, float, float]], sample_rate: int = 22050) -> bytes:
    """
    Synthesize short percussive/tonal chess sound effects into an in-memory WAV buffer.
    Each tuple in tones is (freq_hz, duration_sec, volume_0_to_1).
    """
    frames = bytearray()
    for freq, dur, vol in tones:
        n_samples = int(sample_rate * dur)
        for i in range(n_samples):
            t = i / sample_rate
            # Fast exponential decay envelope for crisp wooden/chime feel
            env = math.exp(-t * (12.0 / max(dur, 0.02)))
            sample = math.sin(2.0 * math.pi * freq * t)
            if freq > 0:
                sample += 0.35 * math.sin(2.0 * math.pi * (freq * 1.97) * t)
            val = int(max(-1.0, min(1.0, sample * env * vol)) * 32767)
            frames.extend(struct.pack("<h", val))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    return buf.getvalue()


class SoundManager:
    """Manages synthesized game sounds; degrades silently when audio is unavailable."""

    def __init__(self):
        self.enabled = True
        self._available = False
        self._sounds: dict[str, p.mixer.Sound] = {}
        self._init_mixer()

    def _init_mixer(self):
        try:
            if not p.mixer.get_init():
                p.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            specs = {
                "move": [(260, 0.06, 0.35)],
                "capture": [(170, 0.08, 0.55), (120, 0.05, 0.35)],
                "check": [(660, 0.09, 0.45), (880, 0.12, 0.45)],
                "castle": [(260, 0.05, 0.35), (320, 0.06, 0.35)],
                "promote": [(523, 0.07, 0.4), (659, 0.07, 0.4), (784, 0.12, 0.45)],
                "game_over": [(440, 0.12, 0.4), (349, 0.12, 0.4), (294, 0.22, 0.45)],
            }
            for name, tones in specs.items():
                wav_data = _build_wav_bytes(tones)
                self._sounds[name] = p.mixer.Sound(file=io.BytesIO(wav_data))
            self._available = True
        except Exception:
            self._available = False

    def toggle(self) -> bool:
        self.enabled = not self.enabled
        return self.enabled

    def play(self, name: str):
        if self.enabled and self._available:
            snd = self._sounds.get(name)
            if snd is not None:
                try:
                    snd.play()
                except Exception:
                    pass
