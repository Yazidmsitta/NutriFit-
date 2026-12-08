"""Conservative service-context evidence from light, elliptical plate rims."""
import cv2
import numpy as np


def service_context(image, masks):
    """Return support coverage and flag only detached, cropped secondary regions."""
    if len(masks) < 2:
        return {key: dict(status='served', support_fraction=None) for key in masks}
    height, width = image.shape[:2]
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    light = ((hsv[:, :, 1] < 50) & (hsv[:, :, 2] > 155)).astype('uint8')
    size = max(3, round(min(height, width) * .016) | 1)
    light = cv2.morphologyEx(light, cv2.MORPH_CLOSE,
                            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
    contours, _ = cv2.findContours(light, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    fractions = dict.fromkeys(masks, 0.0)
    for contour in contours:
        area = cv2.contourArea(contour)
        if len(contour) < 5 or area < .015 * height * width:
            continue
        ellipse = cv2.fitEllipse(contour)
        (x, y), (short, long), _ = ellipse
        ellipse_area = np.pi * short * long / 4
        if not (0 < x < width and 0 < y < height and short >= .55 * long
                and .20 * ellipse_area <= area <= 1.10 * ellipse_area):
            continue
        support = cv2.ellipse(np.zeros((height, width), 'uint8'), ellipse, 1, -1).astype(bool)
        for key, mask in masks.items():
            count = np.count_nonzero(mask)
            if count:
                fractions[key] = max(fractions[key], np.count_nonzero(mask & support) / count)

    areas = {key: np.count_nonzero(mask) for key, mask in masks.items()}
    main = max(areas, key=areas.get)
    occupied = np.count_nonzero(np.logical_or.reduce(list(masks.values())))
    dominant = occupied > 0 and areas[main] >= .70 * occupied
    distance = cv2.distanceTransform((~masks[main]).astype('uint8'), cv2.DIST_L2, 5)
    result = {}
    for key, mask in masks.items():
        touches_edge = any(edge.any() for edge in (mask[0], mask[-1], mask[:, 0], mask[:, -1]))
        detached = areas[key] > 0 and distance[mask].min() >= .10 * min(height, width)
        uncertain = key != main and dominant and touches_edge and detached and fractions[key] < .90
        result[key] = dict(status='indeterminate' if uncertain else 'served',
                           support_fraction=fractions[key], touches_edge=bool(touches_edge),
                           detached=bool(detached))
    return result
