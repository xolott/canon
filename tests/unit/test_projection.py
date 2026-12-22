from unittest import TestCase
from domain.projection import projected_end


class ProjectionTests(TestCase):
    def test_reversal(self):
        a, b = (0, 0, 0), (3, 4, 0)
        self.assertEqual(projected_end(a, b, 'DIRECT'), b)
        self.assertEqual(projected_end(a, b, 'X'), (3, 0, 0))
        self.assertEqual(projected_end(b, a, 'X'), (0, 4, 0))
        with self.assertRaises(ValueError):
            projected_end(a, b, 'Z')
