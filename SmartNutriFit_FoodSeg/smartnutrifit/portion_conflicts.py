"""Experimental mask conflict resolver. No GT, nutrition or model inference.
Not enabled in the application until a validation gate explicitly selects it.
"""
import numpy as np


def resolve_conflicts(classes, scores, areas, intersections, retained, *, confidence=.25,
                      mask_iou=.95, mutual_coverage=.97, winner_score=.70, winner_margin=.25):
    classes=np.asarray(classes);scores=np.asarray(scores);areas=np.asarray(areas)
    intersections=np.asarray(intersections)
    ids=[int(i) for i in retained if scores[i]>=confidence and classes[i]!=0 and areas[i]>0]
    ids.sort(key=lambda i:(-scores[i],i))
    edges={i:set() for i in ids}
    evidence={}
    for n,i in enumerate(ids):
        for j in ids[n+1:]:
            common=float(intersections[i,j]);union=float(areas[i]+areas[j]-common)
            iou=common/union if union else 0.
            cover=min(common/areas[i],common/areas[j])
            if iou>=mask_iou and cover>=mutual_coverage:
                edges[i].add(j);edges[j].add(i);evidence[tuple(sorted((i,j)))]=(iou,cover)
    used=set();records=[]
    for seed in ids:
        if seed in used:continue
        pending=[seed];component=set()
        while pending:
            i=pending.pop()
            if i in component:continue
            component.add(i);pending.extend(edges[i]-component)
        used.update(component)
        members=sorted(component,key=lambda i:(-scores[i],i));best=members[0]
        links=[evidence.get(tuple(sorted((i,j)))) for n,i in enumerate(members) for j in members[n+1:]]
        clique=all(link is not None for link in links)
        conflict=len(set(int(classes[i]) for i in members))>1
        margin=float(scores[best]-scores[members[1]]) if len(members)>1 else None
        confident=(not conflict or (clique and scores[best]>=winner_score and margin>=winner_margin))
        records.append(dict(representative_id=best,member_ids=members,
            class_id=int(classes[best]) if confident else -1,score=float(scores[best]),
            needs_confirmation=not confident,complete_spatial_agreement=clique,
            score_margin=margin,min_pair_iou=min((x[0] for x in links if x),default=None),
            min_mutual_coverage=min((x[1] for x in links if x),default=None),
            action='uncertain_one_region' if not confident else 'supported_winner' if conflict else 'single_region'))
    return records


def mask_intersections(masks):
    masks=np.asarray(masks,dtype=bool)
    areas=masks.sum(axis=(1,2)).astype(np.int64)
    matrix=np.diag(areas)
    for i in range(len(masks)):
        for j in range(i):
            matrix[i,j]=matrix[j,i]=np.count_nonzero(masks[i]&masks[j])
    return areas,matrix
