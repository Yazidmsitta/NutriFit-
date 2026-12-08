"""Planar ArUco calibration and weight estimates from measured portions."""
from collections import defaultdict
from hashlib import sha256
from math import isfinite
from statistics import mean, median

import cv2
import numpy as np

MARKER_ID = 7
SIDE_CM = 5.0
DICTIONARY = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
METHOD = 'aruco_planar_area_v1'


def detect_scale(image):
    corners, ids, _ = cv2.aruco.ArucoDetector(DICTIONARY).detectMarkers(image)
    matches = [] if ids is None else [c.reshape(4, 2) for c, i in zip(corners, ids.flat) if i == MARKER_ID]
    if len(matches) != 1:
        raise ValueError('Repère ArUco absent ou détecté plusieurs fois.')
    points = matches[0]
    height, width = image.shape[:2]
    edges = np.linalg.norm(np.roll(points, -1, axis=0) - points, axis=1)
    if (edges.min() < 45 or edges.max() / edges.min() > 1.5
            or not cv2.isContourConvex(points)
            or np.any(points < 5) or np.any(points > np.array([width, height]) - 6)):
        raise ValueError('Repère trop petit, trop incliné ou trop proche du bord.')
    patch = cv2.warpPerspective(image, cv2.getPerspectiveTransform(
        points, np.float32([[0, 0], [59, 0], [59, 59], [0, 59]])), (60, 60))
    gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY) if patch.ndim == 3 else patch
    if np.percentile(gray, 90) - np.percentile(gray, 10) < 65:
        raise ValueError('Contraste du repère insuffisant.')
    transform = cv2.getPerspectiveTransform(
        points, np.float32([[0, 0], [SIDE_CM, 0], [SIDE_CM, SIDE_CM], [0, SIDE_CM]]))
    return transform, points


def union_area(masks, transform):
    union = np.logical_or.reduce([np.asarray(mask, dtype=bool) for mask in masks])
    y, x = np.nonzero(union)
    denominator = transform[2, 0] * x + transform[2, 1] * y + transform[2, 2]
    if not x.size or np.any(denominator <= 0.2) or np.any(denominator >= 5):
        raise ValueError('Surface hors du plan calibrable.')
    # Integrate the projective area scale over the visible pixel union.
    return float(np.sum(abs(np.linalg.det(transform)) / denominator**3))


def build_profiles(records):
    """Require independent calibration and validation sessions for each profile."""
    groups = defaultdict(list)
    sessions, images = {}, {}
    samples = set()
    for row in records:
        split, session, image = (row[k] for k in ('split', 'session', 'image_sha256'))
        key = (row['class_id'], row['preparation'])
        sample = (image, key)
        if (split not in ('calibration', 'validation') or not session.strip()
                or len(image) != 64 or any(c not in '0123456789abcdef' for c in image)
                or sample in samples or sessions.setdefault(session, split) != split
                or images.setdefault(image, split) != split):
            raise ValueError('Doublon ou fuite entre calibration et validation.')
        samples.add(sample)
        if (row.get('weight_source') != 'scale' or row.get('area_method') != METHOD
                or not row.get('evidence') or not row['preparation'].strip()
                or type(row['class_id']) is not int or not 1 <= row['class_id'] <= 104):
            raise ValueError('Pesée, protocole de surface et référence de mesure requis.')
        area, weight = float(row['area_cm2']), float(row['weight_g'])
        if not all(isfinite(v) and v > 0 for v in (area, weight)):
            raise ValueError('Surface et poids doivent être positifs et finis.')
        groups[key].append((split, session, area, weight))
    profiles = {}
    for key, rows in groups.items():
        training = [(s, a, w) for split, s, a, w in rows if split == 'calibration']
        testing = [(a, w) for split, _, a, w in rows if split == 'validation']
        if len(training) < 3 or len({s for s, _, _ in training}) < 2 or len(testing) < 2:
            continue
        coefficient = median(w / a for _, a, w in training)
        errors = [coefficient * a - w for a, w in testing]
        profiles[key] = dict(g_per_cm2=coefficient, calibration_count=len(training),
                             validation_count=len(errors), mae_g=mean(map(abs, errors)),
                             bias_g=mean(errors), min_cm2=min(a for _, a, _ in training),
                             max_cm2=max(a for _, a, _ in training))
    return profiles
