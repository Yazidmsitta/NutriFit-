"""Synthetic fixtures only. The production database is never used."""
import json
from pathlib import Path
import tempfile
import unittest

from smartnutrifit.weight_validation import error, load_export, load_views, report, save_view, weight


def fixture(sha='synthetic-a', meal='synthetic-meal', partition='test', predicted=110):
    return dict(sha=sha, meal=meal, photo=f'{sha}.png', partition=partition,
                source_export='synthetic', predicted=predicted, actual=None, complete_weighing=False,
                portions=[dict(id='food-1', reference_id='portion-a', name='Synthetic food',
                               predicted=80, actual=60, used=60, source='user_entered', preparation='')])


class WeightValidationTests(unittest.TestCase):
    def test_partitions_and_photo_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / 'synthetic.sqlite3'
            first = fixture()
            save_view(db, first)
            save_view(db, fixture('synthetic-b'))
            with self.assertRaises(ValueError):
                save_view(db, fixture('synthetic-c', partition='calibration'))
            with self.assertRaises(ValueError):
                save_view(db, fixture(meal='different', partition='validation'))
            self.assertEqual(len(load_views(db)), 2)

    def test_partial_and_missing_portions(self):
        view = fixture()
        view['portions'].append(dict(id=None, reference_id='missed', name='Synthetic missing',
                                     actual=40, predicted=None, used=None))
        partial = report([view])['test']
        self.assertEqual(partial['evaluable_meals'], 0)
        self.assertEqual(partial['evaluable_portions'], 1)
        self.assertEqual(partial['missed_portions'], 1)
        self.assertEqual(partial['portion_mae_g'], 20)
        view['complete_weighing'] = True
        complete = report([view])['test']
        self.assertEqual(complete['mae_g'], 10)
        self.assertEqual(complete['bias_g'], 10)
        self.assertEqual(complete['detail'][0]['views'][0]['actual'], 100)

    def test_meal_balancing_and_variation(self):
        a, b, c = fixture(), fixture('synthetic-b', predicted=130), fixture('synthetic-c', 'other', predicted=90)
        for view in (a, b, c):
            view['actual'] = 100
        b['portions'][0]['predicted'] = 85
        result = report([a,b,c])['test']
        self.assertEqual(result['mae_g'], 15)
        self.assertEqual(result['bias_g'], 5)
        self.assertEqual(result['detail'][0]['total_range_g'], 20)
        self.assertEqual(result['detail'][0]['portion_range_g'], {'portion-a': 5})
        self.assertIsNone(error(10, 0)['relative_pct'])
        self.assertEqual(error(120, 100)['relative_pct'], 20)
        for invalid in ('nan', 'inf', '-1'):
            with self.assertRaises(ValueError):
                weight(invalid)

    def test_export_keeps_allocation_and_used_weight_separate(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'nutrition_synthetic.json'
            path.write_text(json.dumps(dict(photo_sha256='synthetic', foodcnn={'grams':110},
                rows=[dict(ingredient_id='p', validated_name='synthetic', weight_g=65, weight_source='user_entered')],
                portions=[dict(allocation_g=80, preparation='synthetic prep')])))
            before = path.read_bytes()
            data = load_export(path)
            p, = data['portions']
            self.assertEqual((p['predicted'], p['used'], p['source']), (80, 65, 'user_entered'))
            self.assertEqual(path.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
