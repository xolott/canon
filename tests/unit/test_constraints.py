from unittest import TestCase
from domain.constraints import displacement


class ConstraintTests(TestCase):
    def test_switch(self):
        delta = (3, 4, 6)
        self.assertEqual(displacement(delta, 'Z', True), (3, 4, 0))
        self.assertEqual(displacement(delta, 'X', distance=-2), (-2, 0, 0))
        self.assertEqual(displacement(delta, 'Z'), (0, 0, 6))
        self.assertEqual(displacement(delta, 'Z', True, 10), (6, 8, 0))
        with self.assertRaises(ValueError):
            displacement((0, 0, 0), distance=2)
