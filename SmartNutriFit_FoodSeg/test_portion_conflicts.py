"""Synthetic geometry tests; no image-specific class rules."""
import unittest
import numpy as np
from smartnutrifit.portion_conflicts import resolve_conflicts, mask_intersections

class ConflictTests(unittest.TestCase):
    def resolve(self,masks,classes,scores,**kwargs):
        areas,common=mask_intersections(np.array(masks))
        return resolve_conflicts(classes,scores,areas,common,list(range(len(classes))),confidence=.1,**kwargs)

    def test_identical_close_classes_are_one_unknown_region(self):
        mask=np.ones((20,20),bool)
        out=self.resolve([mask,mask],[48,50],[.6,.55])
        self.assertEqual(len(out),1);self.assertEqual(out[0]['class_id'],-1)
        self.assertEqual(out[0]['member_ids'],[0,1]);self.assertTrue(out[0]['needs_confirmation'])

    def test_spatial_agreement_and_large_margin_select_one(self):
        mask=np.ones((20,20),bool)
        out=self.resolve([mask,mask],[48,50],[.9,.4])
        self.assertEqual(len(out),1);self.assertEqual(out[0]['class_id'],48)
        self.assertFalse(out[0]['needs_confirmation'])

    def test_touching_and_partial_overlap_stay_separate(self):
        a=np.zeros((20,40),bool);a[:,:20]=True
        for start in [10,20]:
            b=np.zeros_like(a);b[:,start:start+20]=True
            self.assertEqual(len(self.resolve([a,b],[48,50],[.9,.8])),2)

    def test_small_contained_food_is_not_a_duplicate(self):
        a=np.ones((20,20),bool);b=np.zeros_like(a);b[:5,:5]=True
        self.assertEqual(len(self.resolve([a,b],[48,50],[.9,.4])),2)

    def test_three_competing_classes_not_arbitrarily_chosen(self):
        a=np.ones((20,20),bool)
        out=self.resolve([a,a,a],[48,50,54],[.7,.68,.65])
        self.assertEqual(len(out),1);self.assertEqual(out[0]['class_id'],-1)
        self.assertEqual(len(out[0]['member_ids']),3)

    def test_low_score_winner_does_not_become_certain(self):
        a=np.ones((20,20),bool)
        out=self.resolve([a,a],[48,50],[.49,.11],winner_score=.5,winner_margin=.15)
        self.assertTrue(out[0]['needs_confirmation'])

    def test_empty_and_zero_area(self):
        areas=np.zeros(1);common=np.zeros((1,1))
        self.assertEqual(resolve_conflicts([48],[.9],areas,common,[0]),[])
        self.assertEqual(resolve_conflicts([],[],[],np.empty((0,0)),[]),[])

    def test_background_is_not_a_food_portion(self):
        a=np.ones((20,20),bool)
        self.assertEqual(self.resolve([a],[0],[.99]),[])

if __name__=='__main__':unittest.main()
