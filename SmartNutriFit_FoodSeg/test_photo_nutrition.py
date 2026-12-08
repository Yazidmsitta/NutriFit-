"""Tests for geometry, independent calibration and local photo-to-nutrition HTTP flow."""
import hashlib
import os
from pathlib import Path
import tempfile
from threading import Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import cv2
import numpy as np

from analyse_nutrition import SUGGESTIONS
from smartnutrifit.food_mass import allocate
from smartnutrifit.nutrition import calculate
from smartnutrifit.photo_nutrition import CIQUAL_ASSUMPTIONS, find_duplicate, resolve_duplicate_pair
from smartnutrifit.photo_nutrition import make_photo_workflow
from smartnutrifit.weight import DICTIONARY, MARKER_ID, METHOD, build_profiles, detect_scale, union_area


class WeightTests(unittest.TestCase):
    def test_raw_fruit_ciqual_references(self):
        import json
        from smartnutrifit.nutrition import calculate
        catalog = json.loads(Path(__file__).with_name('ciqual_nutrition.json').read_bytes())
        for name, code, expected in (
            ('pineapple', '13002', (25.8, .125, 5.85, .25)),
            ('watermelon', '13036', (17.7, .345, 4.165, .25)),
        ):
            with self.subTest(name=name):
                self.assertEqual(SUGGESTIONS[name], code)
                self.assertEqual(catalog['foods'][code]['upper_bound_nutrients'], ['fat_g'])
                result = calculate([{'id': 'fruit', 'corrected_name': name}],
                                   {'fruit': {'food_code': code, 'grams': '50'}}, catalog)
                self.assertTrue(result['complete'])
                self.assertEqual(tuple(result['meal_totals'].values()), expected)

    def test_raw_lettuce_ciqual_reference(self):
        import json
        catalog = json.loads(Path(__file__).with_name('ciqual_nutrition.json').read_bytes())
        code = SUGGESTIONS['lettuce']
        self.assertEqual(code, '20031')
        self.assertIn('sans assaisonnement', CIQUAL_ASSUMPTIONS[code])
        result = calculate([dict(id='l', corrected_name='lettuce')],
                           {'l': dict(grams='100', food_code=code)}, catalog)
        self.assertTrue(result['complete'])
        self.assertEqual(result['meal_totals'],
                         dict(kcal=14.7, protein_g=1.35, carbs_g=1.22, fat_g=.20))

    def test_ciqual_mapping_and_missing_reference(self):
        import json
        catalog = json.loads(Path(__file__).with_name('ciqual_nutrition.json').read_bytes())
        self.assertEqual(SUGGESTIONS['cauliflower'], '20017')
        for name in ('sausage', 'corn'):
            code = SUGGESTIONS[name]
            self.assertIn(code, CIQUAL_ASSUMPTIONS)
            self.assertIn(code, catalog['foods'])
        rows = [dict(id=name, corrected_name=name) for name in ('cauliflower','fish','unknown')]
        entries = {row['id']: dict(grams='200', food_code=SUGGESTIONS.get(row['id'])) for row in rows}
        result = calculate(rows, entries, catalog)
        self.assertEqual(result['subtotal'], dict(kcal=41.8, protein_g=3.2, carbs_g=3.2, fat_g=.92))
        self.assertIsNone(result['meal_totals'])
        self.assertEqual([r['status'] for r in result['rows']], ['calculated','missing_reference','missing_reference'])

    def test_duplicate_requires_near_identity_and_score_margin(self):
        first = dict(name='cauliflower', class_id=72, score=.77)
        second = dict(name='potato', class_id=70, score=.47)
        mask = np.ones((10, 10), dtype=bool)
        self.assertEqual(find_duplicate(first, second, mask, mask)['ignored_class'], 70)
        self.assertIsNone(find_duplicate(first, dict(second, score=.74), mask, mask)['ignored_class'])
        shifted = mask.copy()
        shifted[0] = False
        self.assertIsNone(find_duplicate(first, second, mask, shifted)['ignored_class'])

    def test_near_identical_pair_and_third_competitor(self):
        rice = dict(id=0, name='rice', class_id=66, score=.894)
        corn = dict(id=1, name='corn', class_id=59, score=.477)
        a = np.ones((1000,), dtype=bool)
        b = a.copy()
        b[:15] = False
        masks = {0: a, 1: b}
        decision = resolve_duplicate_pair(rice, corn, masks)
        self.assertEqual(decision['ignored_class'], 59)
        self.assertEqual(decision['rule'], 'near_identical_large_score_gap')
        self.assertIsNone(resolve_duplicate_pair(dict(rice, score=.81), corn, masks)['ignored_class'])
        decision = resolve_duplicate_pair(rice, corn, {**masks, 2: b})
        self.assertIsNone(decision['ignored_class'])
        self.assertEqual(decision['blocked_by_instances'], [2])

    def test_touching_and_contained_foods_are_distinct(self):
        first = dict(name='a', class_id=1, score=.95)
        second = dict(name='b', class_id=2, score=.40)
        a, b, small = [np.zeros(100, dtype=bool) for _ in range(3)]
        a[:50] = True
        b[50:] = True
        small[:10] = True
        self.assertIsNone(find_duplicate(first, second, a, b))
        self.assertIsNone(find_duplicate(first, second, a, small))

    def test_allocate_overlap_and_rounding(self):
        self.assertEqual(allocate(100.01, {'a': [[1, 1, 0]], 'b': [[0, 1, 1]]}),
                         {'a': 50.01, 'b': 50.0})
        self.assertEqual(allocate(100, {}), {})
        self.assertEqual(allocate(100, {'a': [[0]]}), {})


    def test_marker_and_union(self):
        frame = np.full((400, 400), 255, np.uint8)
        frame[50:150, 50:150] = cv2.aruco.generateImageMarker(DICTIONARY, MARKER_ID, 100)
        matrix, corners = detect_scale(frame)
        self.assertEqual(corners.shape, (4, 2))
        a, b = [np.zeros_like(frame, dtype=bool) for _ in range(2)]
        a[180:230, 50:100] = True
        b[180:230, 75:125] = True
        self.assertAlmostEqual(union_area([a, b], matrix), 3750 * (5 / 99)**2, places=5)

    def test_perspective_area(self):
        matrix = np.array([[.1, 0, 0], [0, .1, 0], [.002, 0, 1.]])
        mask = np.ones((100, 100), dtype=bool)
        expected = np.sum(.01 / (1 + .002 * np.arange(100))**3) * 100
        self.assertAlmostEqual(union_area([mask], matrix), expected)
        with self.assertRaises(ValueError):
            detect_scale(np.full((400, 400), 255, np.uint8))

    def test_validation_does_not_change_coefficient(self):
        rows = [dict(class_id=42, preparation='rondelles', split=split, session=session,
                     image_sha256=hashlib.sha256(str(i).encode()).hexdigest(), weight_source='scale',
                     area_method=METHOD, evidence='test fixture', area_cm2=20, weight_g=weight)
                for i, (split, session, weight) in enumerate([
                    ('calibration', 'a', 20), ('calibration', 'a', 22), ('calibration', 'b', 24),
                    ('validation', 'c', 30), ('validation', 'c', 40)])]
        profile = build_profiles(rows)[42, 'rondelles']
        self.assertEqual(profile['g_per_cm2'], 1.1)
        self.assertEqual(profile['mae_g'], 13)
        rows[-1]['session'] = 'a'
        with self.assertRaises(ValueError):
            build_profiles(rows)


@unittest.skipUnless(os.environ.get('SMARTNUTRIFIT_GPU_TEST'), 'Enable explicitly for CUDA integration')
class PhotoIntegrationTests(unittest.TestCase):
    def test_real_upload_and_manual_correction(self):
        import json
        root = Path(__file__).resolve().parent
        catalog = json.loads((root / 'ciqual_nutrition.json').read_bytes())
        # Redirect outputs only. Models and configuration stay in the project.
        with tempfile.TemporaryDirectory() as temp:
            route = make_photo_workflow(root, catalog, SUGGESTIONS, 'cuda:0',
                                        jobs=Path(temp))
            class Handler(BaseHTTPRequestHandler):
                def do_GET(self):
                    route(self, self.path)
                def do_POST(self):
                    route(self, self.path)

            with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
                thread = Thread(target=server.serve_forever)
                thread.start()
                base = f'http://127.0.0.1:{server.server_port}'
                try:
                    with urlopen(Request(base + '/photo', data=(root / 'images/test8.png').read_bytes())) as response:
                        path = response.read().decode()
                    with urlopen(base + path) as response:
                        html = response.read().decode()
                    self.assertIn('poids réparti automatiquement', html)
                    self.assertIn('Poids total estimé par FoodCNN', html)
                    self.assertIn('cuda:0', html)
                    self.assertIn('Repère ArUco absent', html)
                    with urlopen(base + path + '/preview') as response:
                        self.assertEqual(response.headers.get_content_type(), 'image/png')
                    data = urlencode({'action':'save', 'class-portion-42':'42', 'grams-portion-42':'100',
                                      'food-portion-42':'13021'}).encode()
                    with urlopen(Request(base + path, data=data)) as response:
                        self.assertIn('60.9 kcal', response.read().decode())
                    result, = Path(temp).glob('*/nutrition_*.json')
                    payload = json.loads(result.read_bytes())
                    self.assertEqual(len(payload['rows']), 3)
                    row, = [r for r in payload['rows'] if r['validated_name'] == 'kiwi']
                    self.assertEqual(row['weight_source'], 'user_entered')
                    self.assertEqual(row['original_name'], 'kiwi')
                    self.assertEqual(row['nutrients']['kcal'], 60.9)
                    self.assertEqual(payload['allocated_total_g'], payload['foodcnn']['grams'])
                    self.assertEqual(payload['foodcnn']['device'], 'cuda:0')
                    with urlopen(Request(base + '/photo', data=(root / 'images/plat_off.png').read_bytes())) as response:
                        second = response.read().decode()
                    with urlopen(Request(base + second, data=urlencode({'action':'save'}).encode())) as response:
                        self.assertIn('Total nutritionnel', response.read().decode())
                    second_result, = (Path(temp) / second.rsplit('/',1)[-1]).glob('nutrition_*.json')
                    payload = json.loads(second_result.read_bytes())
                    self.assertEqual({r['validated_name'] for r in payload['rows']}, {'shrimp','pasta'})
                    self.assertTrue(payload['complete'])
                    self.assertTrue(all(r['weight_source']=='foodcnn_area_share' for r in payload['rows']))
                    self.assertEqual(round(sum(r['weight_g'] for r in payload['rows']),2),
                                     payload['foodcnn']['grams'])
                    print(payload['foodcnn'], [(r['validated_name'],r['weight_g']) for r in payload['rows']])
                    with urlopen(Request(base + '/photo', data=(root / 'images/test7.png').read_bytes())) as response:
                        third = response.read().decode()
                    with urlopen(base + third) as response:
                        html = response.read().decode()
                    for expected in ('Chou-fleur', 'Saucisse', 'Maïs', 'Total nutritionnel',
                                     'écartée automatiquement', 'comme référence'):
                        self.assertIn(expected, html)
                    with urlopen(Request(base + third, data=urlencode({'action':'save'}).encode())) as response:
                        self.assertIn('Résultat enregistré avec succès', response.read().decode())
                    third_result, = (Path(temp) / third.rsplit('/',1)[-1]).glob('nutrition_*.json')
                    payload = json.loads(third_result.read_bytes())
                    self.assertTrue(payload['complete'])
                    self.assertEqual({r['validated_name'] for r in payload['rows']},
                                     {'sausage', 'corn', 'cauliflower'})
                    self.assertEqual(payload['allocated_total_g'], payload['foodcnn']['grams'])
                    self.assertEqual(payload['possible_duplicates'][0]['ignored_class'], 70)
                    with urlopen(Request(base + third, data=urlencode({'class-portion-70':'70'}).encode())) as response:
                        self.assertIn('Bilan incomplet', response.read().decode())
                    print('test7', payload['foodcnn'], [(r['validated_name'], r['weight_g']) for r in payload['rows']],
                          payload['meal_totals'])
                finally:
                    server.shutdown()
                    thread.join()


class ReliabilityTests(unittest.TestCase):
    def test_consistent_weights_and_partial_bilan(self):
        from smartnutrifit.photo_nutrition import assess_reliability
        self.assertEqual(assess_reliability({'complete': True}, [], 300, {'a': 150, 'b': 150}, []),
                         ('complete', []))
        self.assertEqual(assess_reliability({'complete': False}, [], None, {}, []), ('partial', []))

    def test_mass_and_class_warnings_do_not_change_allocations(self):
        from smartnutrifit.photo_nutrition import assess_reliability
        result = {'complete': True}
        masses = {'a': 1800, 'b': 100}
        metrics = [{'needs_class_review': True, 'service_context': {'status': 'indeterminate'}}]
        status, warnings = assess_reliability(result, metrics, 2000, masses, [{'iou': .95}])
        self.assertEqual(status, 'uncertain')
        self.assertEqual(len(warnings), 6)
        self.assertEqual(masses, {'a': 1800, 'b': 100})
        self.assertTrue(result['complete'])


if __name__ == '__main__':
    unittest.main()
