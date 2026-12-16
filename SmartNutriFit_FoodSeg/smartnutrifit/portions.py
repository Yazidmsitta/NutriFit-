def group_portions(regions, class_names):
    """Group regions of the same food class within one meal."""
    groups = {}
    for index, region in enumerate(regions):
        class_id = region['class_id']
        portion = groups.setdefault(class_id, {
            'id': f'portion-{class_id}', 'class_id': class_id,
            'name': class_names[class_id] if class_id in class_names else class_names[str(class_id)],
            'region_indices': [],
        })
        portion['region_indices'].append(index)
    return list(groups.values())
