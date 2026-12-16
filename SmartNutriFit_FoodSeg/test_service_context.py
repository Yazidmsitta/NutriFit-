import unittest

import cv2
import numpy as np

from smartnutrifit.service_context import service_context


class ServiceContextTests(unittest.TestCase):
    def test_separate_plate_protects_cropped_side(self):
        image = np.full((200, 320, 3), (25, 65, 100), dtype=np.uint8)
        main = np.zeros(image.shape[:2], dtype=bool)
        main[60:150, 20:130] = True
        side = np.zeros_like(main)
        side[72:90, 300:] = True
        masks = {'main': main, 'side': side}
        self.assertEqual(service_context(image, masks)['side']['status'], 'indeterminate')
        cv2.ellipse(image, (295, 80), (45, 40), 0, 0, 360, (235, 235, 235), -1)
        result = service_context(image, masks)
        self.assertEqual(result['side']['status'], 'served')
        self.assertGreaterEqual(result['side']['support_fraction'], .9)

    def test_distance_or_missing_support_alone_keeps_side(self):
        image = np.zeros((200, 320, 3), dtype=np.uint8)
        main = np.zeros(image.shape[:2], dtype=bool)
        side = np.zeros_like(main)
        main[40:160, 10:130] = True
        side[70:100, 250:275] = True
        result = service_context(image, {'main': main, 'side': side})
        self.assertEqual(result['side']['status'], 'served')
