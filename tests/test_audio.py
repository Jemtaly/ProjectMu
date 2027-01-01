import unittest
from unittest.mock import Mock

import numpy as np

from mu.audio import FUNCS, AudioSettings
from mu.tone import Tone


class AudioSettingsTest(unittest.TestCase):
    def test_harmonic_overshoot_saturates_instead_of_wrapping(self):
        tone = Mock(spec=Tone, pitch=0, total_secs=0.1)
        times = np.linspace(0, tone.total_secs, 4410)
        for name in ("square", "sawtooth"):
            wave = FUNCS[name](times, 440.0)
            steady = (times >= 0.01) & (times <= 0.09)
            high = steady & (wave > 1)
            low = steady & (wave < -1)
            self.assertTrue(high.any() and low.any())

            for width, dtype, peak, trough in [(1, np.uint8, 255, 1), (2, np.int16, 32767, -32767)]:
                with self.subTest(timbre=name, width=width):
                    settings = AudioSettings(FUNCS[name], 0.01, 0.01, 1.0, 44100, width)
                    samples = np.frombuffer(settings.gen_wave(tone), dtype=dtype)
                    np.testing.assert_array_equal(samples[high], peak)
                    np.testing.assert_array_equal(samples[low], trough)

    def test_zero_duration_only_disables_the_corresponding_ramp(self):
        tone = Mock(spec=Tone, pitch=0, total_secs=1.0)
        cases = [
            (0, 0, [1, 1, 1, 1, 1]),
            (0, 0.5, [1, 1, 1, 0.5, 0]),
            (0.5, 0, [0, 0.5, 1, 1, 1]),
            (0.5, 0.5, [0, 0.5, 1, 0.5, 0]),
        ]
        for attack, decay, expected in cases:
            with self.subTest(attack=attack, decay=decay), np.errstate(divide="raise", invalid="raise"):
                settings = AudioSettings(lambda t, _: np.ones_like(t), attack, decay, 1.0, 5, 2)
                samples = np.frombuffer(settings.gen_wave(tone), dtype=np.int16)
                np.testing.assert_array_equal(samples, np.int16(np.array(expected) * 32767))

    def test_volume_is_applied_before_clipping(self):
        tone = Mock(spec=Tone, pitch=0, total_secs=1.0)
        settings = AudioSettings(lambda t, _: np.full_like(t, 1.5), 0.25, 0.25, 0.5, 3, 2)
        samples = np.frombuffer(settings.gen_wave(tone), dtype=np.int16)
        np.testing.assert_array_equal(samples, [0, int(0.75 * 32767), 0])
