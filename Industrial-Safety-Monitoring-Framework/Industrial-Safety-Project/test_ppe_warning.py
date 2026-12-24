import unittest
from ppe_warning import classify_warning

class PPEWarningTests(unittest.TestCase):
    def test_compliant(self): self.assertEqual(classify_warning(1,0,0)[0], 'c')
    def test_violation(self): self.assertEqual(classify_warning(0,1,0)[0], 'v')
    def test_uncertain(self): self.assertEqual(classify_warning(0,0,1)[0], 'u')
    def test_empty(self): self.assertEqual(classify_warning(0,0,0)[0], 'n')
    def test_violation_priority(self): self.assertEqual(classify_warning(1,1,1)[0], 'v')
    def test_uncertainty_priority(self): self.assertEqual(classify_warning(1,0,1)[0], 'u')

if __name__ == '__main__': unittest.main()
