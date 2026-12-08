"""Fuse spatially corroborated YOLO detections while protecting the reference pass."""
import numpy as np


def overlap(first, second):
    common = np.count_nonzero(first & second)
    return common / max(1, np.count_nonzero(first | second))


def fuse(reference, auxiliary):
    """Accept a relabel only with cross-scale support and a weak reference label."""
    selected, decisions = [], []
    for row, mask in reference:
        compatible = [(other, region) for other, region in auxiliary if overlap(mask, region) >= .75]
        supported = any(other['class_id'] == row['class_id'] and other['resolution'] != 640
                        and other['score'] >= .25 for other, _ in compatible)
        options = [(other, region) for other, region in compatible
                   if other['class_id'] != row['class_id'] and other['resolution'] != 640
                   and other['score'] >= .35 and other['score'] >= row['score'] + .08
                   and any(peer['class_id'] == other['class_id'] and peer['resolution'] != other['resolution']
                           and peer['score'] >= .18 and overlap(region, peer_mask) >= .65
                           for peer, peer_mask in auxiliary)]
        labels = {other['class_id'] for other, _ in options}
        if row['score'] < .38 and not supported and len(labels) == 1:
            replacement, region = max(options, key=lambda item: item[0]['score'])
            decisions.append(dict(action='relabel', before=row, after=replacement,
                                  iou=overlap(mask, region)))
            selected.append((replacement, region))
        else:
            selected.append((row, mask))

    occupied = np.logical_or.reduce([mask for _, mask in selected]) if selected else None
    novel = {}
    existing = {row['class_id'] for row, _ in selected}
    for row, mask in auxiliary:
        if row['resolution'] == 640 or row['score'] < .25 or row['class_id'] in existing:
            continue
        if occupied is not None and np.count_nonzero(mask & occupied) > .15 * row['mask_area_pixels']:
            continue
        novel.setdefault(row['class_id'], {}).setdefault(row['resolution'], []).append((row, mask))
    for scales in novel.values():
        for resolution in sorted(scales, reverse=True):
            candidates = []
            for row, mask in scales[resolution]:
                if all(overlap(mask, prior) < .40 for _, prior in candidates):
                    candidates.append((row, mask))
            repeated = len(candidates) >= 3 and sum(row['score'] >= .50 for row, _ in candidates) >= 2
            corroborated = [(row, mask) for row, mask in candidates if row['score'] >= .50
                            and any(overlap(mask, other) >= .65 for scale, items in scales.items()
                                    if scale != resolution for _, other in items)]
            accepted = candidates if repeated else corroborated
            if accepted and (occupied is None or all(
                    np.count_nonzero(mask & occupied) <= .15 * row['mask_area_pixels']
                    for row, mask in accepted)):
                for row, mask in accepted:
                    selected.append((row, mask))
                    occupied = mask.copy() if occupied is None else occupied | mask
                    decisions.append(dict(action='add', candidate=row,
                                          evidence='repeated_regions' if repeated else 'cross_scale'))
                break

    herbs = [mask for row, mask in selected if row['name'] == 'cilantro mint']
    other_classes = {row['class_id'] for row, _ in selected if row['name'] != 'cilantro mint'}
    dispersed = any(overlap(mask, peer) < .05 for i, mask in enumerate(herbs) for peer in herbs[i + 1:])
    if dispersed and len(other_classes) >= 2:
        herb_area = np.count_nonzero(np.logical_or.reduce(herbs))
        meal_area = np.count_nonzero(np.logical_or.reduce([mask for _, mask in selected]))
        if herb_area <= .15 * meal_area:
            decisions.append(dict(action='garnish', class_name='cilantro mint',
                                  regions=sum(row['name']=='cilantro mint' for row, _ in selected),
                                  area_fraction=herb_area / meal_area))
            selected = [(row, mask) for row, mask in selected if row['name'] != 'cilantro mint']
    return selected, decisions
