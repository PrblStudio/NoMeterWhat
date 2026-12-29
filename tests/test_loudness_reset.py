import unittest

import numpy as np

from nmwmeter.dsp import LoudnessMeter, TruePeakMeter


class LoudnessResetTest(unittest.TestCase):
    def setUp(self):
        self.meter = LoudnessMeter(48000)
        self.tone = 0.1 * np.sin(2 * np.pi * np.arange(144137) / 48)
        # Leave a partial 100 ms block as well as full M and S windows.
        self.meter.process(self.tone, self.tone)
        self.assertIsNotNone(self.meter.integrated)
        self.meter.reset()

    def test_silence_after_reset(self):
        for length in (4800, 144000):
            silence = np.zeros(length)
            self.meter.process(silence, silence)
            self.assertIsNone(self.meter.integrated)
            self.assertIsNone(self.meter.lra)

    def test_new_windows_start_at_reset_sample(self):
        fresh = LoudnessMeter(48000)
        quiet = self.tone * 0.01
        for start, end in ((0, 19199), (19199, 19200), (19200, 143999), (143999, 144000)):
            chunk = quiet[start:end]
            for meter in (fresh, self.meter):
                meter.process(chunk, chunk)
            self.assertEqual(self.meter.integrated, fresh.integrated)
            self.assertEqual(self.meter.lra, fresh.lra)
            self.assertEqual(self.meter.short_term, fresh.short_term)
            self.assertEqual(self.meter.momentary, fresh.momentary)
        self.assertIsNotNone(self.meter.integrated)


class MeterReferenceTest(unittest.TestCase):
    def test_loudness_and_range(self):
        for rate in (44100, 48000, 96000):
            with self.subTest(rate=rate):
                meter = LoudnessMeter(rate)
                tone = 0.1 * np.sin(2 * np.pi * 1000 * np.arange(rate * 6) / rate)
                meter.process(tone, tone)
                self.assertAlmostEqual(meter.integrated, -20.0, delta=0.1)
                meter.process(tone * 0.1, tone * 0.1)
                self.assertAlmostEqual(meter.lra, 20.0, delta=0.2)

    def test_inter_sample_peak(self):
        # Four samples per cycle, shifted so peaks fall between samples.
        x = 0.8 * np.sin(np.pi * np.arange(4800) / 2 + np.pi / 4)
        meter = TruePeakMeter()
        meter.process(x, x)
        peak = meter.process(x, x)
        self.assertAlmostEqual(20 * np.log10(peak / 0.8), 0.0, delta=0.3)
