"""Shared experimental mask filtering, independent of nutrition."""
import numpy as np

def mask_iou(first, second):
    common = np.count_nonzero(first & second)
    union = np.count_nonzero(first | second)
    return float(common / union) if union else 0.0


def filter_masks(classes, scores, masks, threshold, filter_mode="iou", ios_threshold=.90):
    retained, suppressed = [], []
    for index in sorted(range(len(scores)), key=lambda i: (-scores[i], i)):
        for winner in retained:
            if classes[index] != classes[winner]:
                continue
            overlap = mask_iou(masks[index], masks[winner])
            intersection = int(np.count_nonzero(masks[index] & masks[winner]))
            smallest_area = min(int(masks[index].sum()), int(masks[winner].sum()))
            ios = intersection / smallest_area if smallest_area else 0.0
            reasons = []
            if overlap > threshold:
                reasons.append('mask_iou_above_threshold')
            if filter_mode == 'combined' and ios > ios_threshold:
                reasons.append('ios_above_threshold')
            if reasons:
                suppressed.append(dict(
                    removed_id=index, retained_id=winner,
                    class_id=classes[index], removed_score=scores[index],
                    retained_score=scores[winner], mask_iou=overlap, ios=ios,
                    reasons=reasons))
                break
        else:
            retained.append(index)
    return retained, suppressed



def filter_sauce_inside_egg(classes, names, scores, masks, retained):
    removed = []
    excluded = set()
    for sauce in retained:
        if names[classes[sauce]] != 'sauce':
            continue
        sauce_area = int(masks[sauce].sum())
        if not sauce_area:
            continue
        for egg in retained:
            if names[classes[egg]] != 'egg' or scores[sauce] >= scores[egg]:
                continue
            intersection = int(np.count_nonzero(masks[sauce] & masks[egg]))
            coverage = intersection / sauce_area
            if coverage > .95:
                excluded.add(sauce)
                removed.append(dict(
                    removed_id=sauce, retained_id=egg,
                    class_id=classes[sauce], retained_class_id=classes[egg],
                    removed_name='sauce', retained_name='egg',
                    removed_score=scores[sauce], retained_score=scores[egg],
                    sauce_area_pixels=sauce_area, egg_area_pixels=int(masks[egg].sum()),
                    intersection_pixels=intersection, sauce_coverage=coverage,
                    coverage_threshold=.95, mask_iou=mask_iou(masks[sauce], masks[egg]),
                    reasons=['sauce_coverage_by_retained_egg_above_threshold',
                             'sauce_score_lower_than_egg']))
                break
    return [index for index in retained if index not in excluded], removed



def apply_postprocessing(classes, names, scores, masks, mode="combined-crossclass",
                         iou_threshold=.80, ios_threshold=.90):
    if mode not in ("iou", "combined", "combined-crossclass"):
        raise ValueError("Unknown mask filtering mode.")
    same_mode = "combined" if mode == "combined-crossclass" else mode
    retained, suppressed = filter_masks(classes, scores, masks, iou_threshold, same_mode, ios_threshold)
    if mode == "combined-crossclass":
        retained, extra = filter_sauce_inside_egg(classes, names, scores, masks, retained)
        suppressed.extend(extra)
    return retained, suppressed
