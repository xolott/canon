import unittest

from domain.rules import divide


class DivideTests(unittest.TestCase):
    def test_order_and_spacing(self):
        for count in (1, 3, 5):
            for start, end in [(-3, 3), (3, -3)]:
                with self.subTest(count=count, start=start):
                    marks = divide((start, 0, 2), (end, 6, -4), count)
                    self.assertEqual(len(marks), count + 1)
                    for i, (x, y, z) in enumerate(marks):
                        self.assertAlmostEqual(x, start + i * (end - start) / count)
                        self.assertAlmostEqual(y, 6 * i / count)
                        self.assertAlmostEqual(z, 2 - 6 * i / count)

    def test_rejects_invalid_divisions(self):
        origin = (0, 0, 0)
        for end, count in [(origin, 1), ((6, 0, 0), 0), ((6, 0, 0), -1)]:
            with self.subTest(end=end, count=count), self.assertRaises(ValueError):
                divide(origin, end, count)

    def test_nonzero_span_below_edit_threshold(self):
        end = (1e-8, 0, 0)
        self.assertEqual(divide((0, 0, 0), end, 1)[-1], end)
