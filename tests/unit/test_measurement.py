import unittest

from domain.measurement import valid_edit_length


class MeasurementTests(unittest.TestCase):
    def test_edit_cutoff_is_inclusive(self):
        for distance, accepted in [(0, False), (0.5e-6, False), (1e-6, True), (2e-6, True)]:
            with self.subTest(distance=distance):
                self.assertEqual(valid_edit_length(distance), accepted)
