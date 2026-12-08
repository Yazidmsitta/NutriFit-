"""Synthetic masks only: shared filter invariants, no real accuracy claims."""
import unittest
import numpy as np
from smartnutrifit.postprocessing import apply_postprocessing

class SharedFilterTests(unittest.TestCase):
    def setUp(self):
        self.big = np.ones((10, 10), dtype=bool)
        self.small = self.big.copy()
        self.small[2:] = False
        self.names = {1: 'egg', 2: 'sauce', 3: 'bread'}

    def run_filter(self, classes, scores, masks, mode='combined-crossclass'):
        return apply_postprocessing(classes, self.names, scores, np.array(masks), mode)

    def test_iou_and_combined_remain_distinct(self):
        masks = [self.big, self.small]
        self.assertEqual(self.run_filter([1,1], [.8,.4], masks, 'iou')[0], [0,1])
        kept, removed = self.run_filter([1,1], [.8,.4], masks, 'combined')
        self.assertEqual(kept, [0])
        self.assertEqual(removed[0]['reasons'], ['ios_above_threshold'])

    def test_only_retained_higher_score_compared(self):
        kept, removed = self.run_filter([1,1,1], [.3,.9,.6], [self.big]*3)
        self.assertEqual(kept, [1])
        self.assertEqual([r['retained_id'] for r in removed], [1,1])

    def test_crossclass_sauce_coverage(self):
        kept, removed = self.run_filter([1,2], [.8,.4], [self.big,self.small])
        self.assertEqual(kept, [0])
        self.assertEqual(removed[0]['sauce_coverage'], 1)
        self.assertEqual(self.run_filter([1,2], [.8,.4], [self.big,self.small], 'combined')[0], [0,1])

    def test_other_classes_and_higher_score_sauce_preserved(self):
        self.assertEqual(self.run_filter([1,3], [.8,.4], [self.big,self.small])[0], [0,1])
        self.assertEqual(self.run_filter([1,2], [.4,.8], [self.big,self.small])[0], [1,0])

    def test_strict_coverage_threshold(self):
        egg = self.big.copy()
        egg.flat[:5] = False
        self.assertEqual(self.run_filter([1,2], [.8,.4], [egg,self.big])[0], [0,1])

    def test_disjoint_and_empty(self):
        other = ~self.small
        self.assertEqual(self.run_filter([1,1], [.8,.4], [self.small,other])[0], [0,1])
        self.assertEqual(self.run_filter([], [], np.empty((0,10,10))), ([],[]))

if __name__ == '__main__':
    unittest.main()
