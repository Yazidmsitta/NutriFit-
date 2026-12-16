import unittest

import numpy as np

from smartnutrifit.multiscale import fuse
from smartnutrifit.recognition import group_pizza


def candidate(class_id, score, resolution, mask, name='food'):
    return dict(class_id=class_id, score=score, resolution=resolution,
                mask_area_pixels=int(mask.sum()), name=name), mask


class MultiscaleTests(unittest.TestCase):
    def test_relabel_requires_spatial_and_cross_scale_evidence(self):
        mask = np.eye(6, dtype=bool)
        first = candidate(1, .28, 640, mask)
        alternative = candidate(2, .44, 960, mask)
        selected, _ = fuse([first], [alternative])
        self.assertEqual(selected[0][0]['class_id'], 1)
        peer = candidate(2, .22, 640, mask)
        selected, decisions = fuse([first], [alternative, peer])
        self.assertEqual(selected[0][0]['class_id'], 2)
        self.assertEqual(decisions[0]['action'], 'relabel')
        strong = candidate(1, .60, 640, mask)
        selected, _ = fuse([strong], [alternative, peer])
        self.assertEqual(selected[0][0]['class_id'], 1)

    def test_novel_class_requires_evidence_and_free_space(self):
        masks = np.eye(6, dtype=bool)
        reference = [candidate(1, .80, 640, masks[0])]
        repeated = [candidate(2, score, 1280, mask)
                    for score, mask in zip((.60, .55, .32), masks[1:4])]
        selected, _ = fuse(reference, repeated[:1])
        self.assertEqual(len(selected), 1)
        selected, _ = fuse(reference, repeated)
        self.assertEqual([r['class_id'] for r, _ in selected], [1, 2, 2, 2])

    def test_single_small_herb_remains(self):
        masks = np.eye(4, dtype=bool)
        reference = [candidate(89, .8, 640, masks[0], 'cilantro mint'),
                     candidate(24, .8, 640, masks[1]),
                     candidate(58, .8, 640, masks[2])]
        selected, decisions = fuse(reference, [])
        self.assertEqual(len(selected), 3)
        self.assertFalse(decisions)


class PizzaTests(unittest.TestCase):
    def test_composite_keeps_separate_sausage_and_preserves_mask_union(self):
        base, topping, side = [np.zeros((12, 12), dtype=bool) for _ in range(3)]
        base[1:9, 1:9] = True
        base[3:5, 3:5] = False
        topping[3:5, 3:5] = True
        side[10, 10] = True
        selected = [({'name': 'pie'}, base), ({'name': 'sausage'}, topping),
                    ({'name': 'sausage'}, side)]
        ranked = [{'name': 'pizza', 'score': .99}, {'name': 'other', 'score': .01}]
        result, decision = group_pizza(selected, ranked, {61: 'pizza'})
        self.assertEqual([row['name'] for row, _ in result], ['pizza', 'sausage'])
        np.testing.assert_array_equal(result[0][1], base | topping)
        np.testing.assert_array_equal(result[1][1], side)
        self.assertEqual(len(decision['members']), 2)
        ranked[0]['name'] = 'apple_pie'
        result, decision = group_pizza(selected, ranked, {61: 'pizza'})
        self.assertIs(result, selected)
        self.assertIsNone(decision)

    def test_dominant_region_requires_crop_confirmation(self):
        base = np.zeros((20, 20), dtype=bool)
        base[2:16, 2:16] = True
        side = np.zeros_like(base)
        side[17:20, 17:20] = True
        row = dict(name='chicken duck', box_xyxy=[2, 2, 16, 16])
        selected = [(row, base), ({'name': 'sausage'}, side)]
        yes = [{'name': 'pizza', 'score': .99}, {'name': 'other', 'score': .01}]
        no = [{'name': 'pizza', 'score': .52}, {'name': 'other', 'score': .48}]
        result, decision = group_pizza(selected, yes, {61: 'pizza'}, lambda _: yes)
        self.assertEqual([r['name'] for r, _ in result], ['pizza', 'sausage'])
        np.testing.assert_array_equal(result[0][1], base)
        self.assertEqual(decision['crop_ranking'], yes)
        result, decision = group_pizza(selected, yes, {61: 'pizza'}, lambda _: no)
        self.assertIs(result, selected)
        self.assertIsNone(decision)
        result, decision = group_pizza(selected, no, {61: 'pizza'}, lambda _: self.fail('Unexpected crop'))
        self.assertIs(result, selected)
        self.assertIsNone(decision)

    def test_vegetable_toppings_and_same_class_side(self):
        base = np.zeros((24, 24), dtype=bool)
        base[2:18, 2:18] = True
        base[5:8, 5:8] = False
        tomato, pepper, mushroom, side = [np.zeros_like(base) for _ in range(4)]
        tomato[5:8, 5:8] = True
        pepper[10:13, 5:8] = True
        mushroom[5:8, 10:13] = True
        side[19:22, 2:5] = True
        selected = [({'name': name}, mask) for name, mask in zip(
            ('pizza', 'tomato', 'pepper', 'white button mushroom', 'tomato'),
            (base, tomato, pepper, mushroom, side), strict=True)]
        ranking = [{'name': 'pizza', 'score': .99}, {'name': 'other', 'score': .01}]
        result, decision = group_pizza(selected, ranking, {61: 'pizza'})
        self.assertEqual([row['name'] for row, _ in result], ['pizza', 'tomato'])
        self.assertEqual(len(decision['members']), 4)
        np.testing.assert_array_equal(result[0][1], base | tomato | pepper | mushroom)
        np.testing.assert_array_equal(result[1][1], side)
