"""Convert pinned FoodSeg103 semantic masks to audited YOLO polygons."""
import argparse
from collections import Counter
import csv
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(Path(__file__).resolve().parent/'vendor'))
import cv2
import numpy as np
import pyarrow.parquet as pq
from PIL import Image,ImageDraw
import yaml
from ultralytics import YOLO
from ultralytics.data.utils import polygon2mask, verify_image_label

SOURCE = Path(__file__).resolve().parent/'foodseg103_source'
CHECKPOINT = ROOT/'models/yolov8_foodseg/yolov8_foodseg103.pt'

def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def pixel_hash(rgb):
    return hashlib.sha256(str(rgb.shape).encode()+rgb.tobytes()).hexdigest()

def fingerprint(rgb):
    gray=cv2.resize(cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY),(64,64),interpolation=cv2.INTER_AREA)
    dct=cv2.dct(cv2.resize(gray,(32,32)).astype(np.float32))[:16,:16].ravel()[1:]
    return np.packbits(dct>np.median(dct)),gray

def is_simple(points):
    if len(points)<3 or len(points)>2000 or len(np.unique(points,axis=0))!=len(points):
        return False
    a=points.astype(np.float64)
    b=np.roll(a,-1,axis=0)
    minimum=np.minimum(a,b); maximum=np.maximum(a,b)
    # Vectorised bounding-box rejection followed by exact orientation tests.
    pairs=(minimum[:,None,0]<=maximum[None,:,0]) & (maximum[:,None,0]>=minimum[None,:,0])
    pairs &= (minimum[:,None,1]<=maximum[None,:,1]) & (maximum[:,None,1]>=minimum[None,:,1])
    pairs=np.triu(pairs,k=2)
    pairs[0,-1]=False
    i,j=np.nonzero(pairs)
    def cross(u,v,w):
        d=v-u;e=w-u
        return d[:,0]*e[:,1]-d[:,1]*e[:,0]
    return not np.any((cross(a[i],b[i],a[j])*cross(a[i],b[i],b[j])<=0)
                      &(cross(a[j],b[j],a[i])*cross(a[j],b[j],b[i])<=0))

def convert(mask):
    h,w=mask.shape
    lines,regions,qualities=[],[],{}
    reconstructed=np.zeros_like(mask)
    for cid in sorted(int(c) for c in np.unique(mask) if c):
        original=(mask==cid).astype(np.uint8)
        contours,_=cv2.findContours(original,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        predicted=np.zeros_like(mask)
        for contour in contours:
            if cv2.contourArea(contour)<.5:continue
            contour_mask=np.zeros_like(mask)
            cv2.drawContours(contour_mask,[contour],-1,1,cv2.FILLED)
            for tolerance in (.35, .5, .75, 1., 1.5, 2., 0.):
                points=cv2.approxPolyDP(contour,tolerance,True).reshape(-1,2)
                if not is_simple(points):
                    continue
                # Keep each vertex inside its original pixel after float32 decoding
                # and truncation by the Ultralytics rasteriser.
                coordinates=(points.astype(float)+.25)/np.array([w,h])
                text=f'{cid} '+' '.join(f'{v:.8f}' for v in coordinates.ravel())
                decoded=np.array([float(v) for v in text.split()[1:]],dtype=np.float32).reshape(-1,2)*[w,h]
                drawn=polygon2mask((h,w),[decoded],color=1,downsample_ratio=1)
                local_iou=np.count_nonzero((drawn>0)&(contour_mask>0))/max(1,np.count_nonzero((drawn>0)|(contour_mask>0)))
                if local_iou >= .99:
                    break
            else:
                raise ValueError(f'polygon_geometry_class_{cid}')
            predicted |= drawn
            lines.append(text)
            regions.append(dict(class_id=cid,points=coordinates.tolist()))
        intersection=np.count_nonzero((original>0)&(predicted>0))
        union=np.count_nonzero((original>0)|(predicted>0))
        quality=intersection/max(1,union)
        qualities[cid]=quality
        if quality<.98:raise ValueError(f'conversion_iou_class_{cid}_{quality:.5f}')
        reconstructed[predicted>0]=cid
    if not lines:raise ValueError('empty_annotations')
    return lines,regions,qualities

def run(output):
    output.mkdir(parents=True,exist_ok=False)
    for split in ('train','val'):
        for folder in ('images','labels','previews'):
            (output/folder/split).mkdir(parents=True)
    manifest=json.loads((SOURCE/'manifest.json').read_bytes())
    names=YOLO(str(CHECKPOINT)).names
    supplied=json.loads((SOURCE/'id2label.json').read_bytes())
    normal=lambda n:' '.join(n.split()).casefold()
    assert len(supplied)==len(names)==104
    mapping={}
    for key,label in supplied.items():
        matches=[i for i,n in names.items() if normal(n)==normal(label)]
        if len(matches)!=1:raise ValueError(f'Ambiguous class {key} {label}')
        mapping[int(key)]=matches[0]
    assert mapping=={i:i for i in range(104)}
    (output/'class_mapping.json').write_text(json.dumps(dict(source=supplied,target=names,mapping=mapping),indent=2))
    for entry in manifest['files']:
        if entry['path'].endswith('.parquet'):
            path=SOURCE/entry['path']
            assert path.stat().st_size==entry['size'] and digest(path)==entry['lfs']['oid']
    local=[]
    for image in (ROOT/'images').iterdir():
        if image.suffix.lower() in ('.png','.jpg','.jpeg'):
            with Image.open(image) as im:
                rgb=np.asarray(im.convert('RGB'))
            ph,gray=fingerprint(rgb)
            local.append((str(image),pixel_hash(rgb),ph,gray))
    records=[]; rejected=[]; seen={}; source_counts=Counter()
    fingerprints=[]; grays=[]; resolutions=Counter()
    for shard in sorted((SOURCE/'data').glob('*.parquet')):
        split='val' if shard.name.startswith('validation') else 'train'
        parquet=pq.ParquetFile(shard)
        print('SHARD',shard.name,parquet.metadata.num_rows,parquet.schema_arrow,flush=True)
        for batch in parquet.iter_batches(batch_size=8):
            for item in batch.to_pylist():
                source_counts[split]+=1
                identifier=str(item['id'])
                key=f'foodseg_{identifier}'
                source_info=dict(source_id=identifier,split=split,shard=shard.name)
                image_path = label_path = None
                try:
                    with Image.open(BytesIO(item['image']['bytes'])) as opened:
                        rgb=np.asarray(opened.convert('RGB'))
                    with Image.open(BytesIO(item['label']['bytes'])) as opened:
                        mask=np.asarray(opened)
                    resolutions[(split, rgb.shape[1], rgb.shape[0])]+=1
                    if mask.ndim!=2 or mask.shape!=rgb.shape[:2]:
                        raise ValueError('invalid_mask_shape')
                    if set(int(v) for v in np.unique(mask))-set(mapping):
                        raise ValueError('invalid_mask_class')
                    sha=pixel_hash(rgb)
                    ph,gray=fingerprint(rgb)
                    for path,local_sha,local_ph,local_gray in local:
                        if sha==local_sha or (np.unpackbits(ph^local_ph).sum()<=8
                                and np.sqrt(np.mean((gray.astype(float)-local_gray)**2))/255<.06):
                            raise ValueError('local_regression_overlap')
                    if (split,key) in seen:raise ValueError('duplicate_source_id')
                    seen[split,key]=True
                    lines,regions,qualities=convert(mask)
                    image_path=output/'images'/split/(key+'.png')
                    label_path=output/'labels'/split/(key+'.txt')
                    Image.fromarray(rgb).save(image_path,compress_level=3)
                    label_path.write_text('\n'.join(lines)+'\n')
                    checked = verify_image_label((str(image_path), str(label_path), '', False, 104, 0, 0, False))
                    if checked[8] or checked[9] or len(checked[3]) != len(lines):
                        raise ValueError('ultralytics_loader_rejected_or_changed_labels')
                    record=dict(relative_path=image_path.relative_to(output).as_posix(),
                                source=f"EduardoPacheco/FoodSeg103@{manifest['revision']}",
                                source_id=identifier,annotation_status='dataset_provided',
                                annotation_reference=dict(shard=shard.name,mask_column='label',
                                                          source_mask_sha256=hashlib.sha256(mask.tobytes()).hexdigest()),
                                group_id=f'foodseg_{split}_{identifier}',sha256=digest(image_path),
                                label_sha256=digest(label_path),pixel_sha256=sha,split=split,
                                instances=len(lines),class_counts=dict(Counter(r['class_id'] for r in regions)),
                                conversion_min_iou=min(qualities.values()),class_iou=qualities)
                    if sum(r['split']==split for r in records)<8:
                        preview=rgb.copy()
                        for region in regions:
                            cid=region['class_id']
                            points=(np.array(region['points'])*[rgb.shape[1],rgb.shape[0]]).astype(np.int32)
                            cv2.polylines(preview,[points],True,(0,180,120),2)
                            p=tuple(points.mean(axis=0).astype(int))
                            cv2.putText(preview,names[cid],p,cv2.FONT_HERSHEY_SIMPLEX,.4,(255,30,10),1)
                        Image.fromarray(preview).save(output/'previews'/split/(key+'.jpg'))
                    records.append(record);fingerprints.append(ph);grays.append(gray)
                except (ValueError,OSError,KeyError) as error:
                    rejected.append(dict(source_info,reason=str(error)))
                    for failed_path in (image_path, label_path):
                        if failed_path is not None and failed_path.exists():
                            destination = output/'quarantine'/failed_path.relative_to(output)
                            destination.parent.mkdir(parents=True, exist_ok=True)
                            failed_path.rename(destination)
                if sum(source_counts.values())%100==0:
                    print('CONVERTED',dict(source_counts),'accepted',len(records),'rejected',len(rejected),flush=True)
    # Remove exact duplicates and conservatively quarantine near matches across splits.
    exclude=set(); hashes={}; tests=np.array(fingerprints)
    validation=[i for i,r in enumerate(records) if r['split']=='val']
    for i in sorted(range(len(records)),key=lambda i:records[i]['split']!='val'):
        r=records[i]
        if r['pixel_sha256'] in hashes:
            exclude.add(i);rejected.append(dict(source_id=r['source_id'],split=r['split'],reason='exact_pixel_duplicate'))
        else:hashes[r['pixel_sha256']]=i
    for i,r in enumerate(records):
        if r['split']!='train' or i in exclude:continue
        distances=np.unpackbits(tests[validation]^tests[i],axis=1).sum(axis=1)
        for index in np.where(distances<=8)[0]:
            j=validation[index]
            rmse=float(np.sqrt(np.mean((grays[i].astype(float)-grays[j])**2))/255)
            if rmse<.06:
                exclude.add(i)
                rejected.append(dict(source_id=r['source_id'],split='train',
                                     reason='near_duplicate_validation',match_id=records[j]['source_id'],rmse=rmse))
                break
    for i in sorted(exclude):
        r=records[i]
        for path in (output/r['relative_path'],output/'labels'/r['split']/(Path(r['relative_path']).stem+'.txt')):
            dest=output/'quarantine'/path.relative_to(output)
            dest.parent.mkdir(parents=True,exist_ok=True)
            path.rename(dest)
    records=[r for i,r in enumerate(records) if i not in exclude]
    classes=[]
    for cid,name in names.items():
        row=dict(class_id=cid,name=name)
        for split in ('train','val'):
            subset=[r for r in records if r['split']==split]
            row[split+'_images']=sum(cid in r['class_counts'] for r in subset)
            row[split+'_polygons']=sum(r['class_counts'].get(cid,0) for r in subset)
        classes.append(row)
    with (output/'class_counts.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(classes[0]));writer.writeheader();writer.writerows(classes)
    (output/'provenance.json').write_text(json.dumps(dict(images=records),ensure_ascii=False,indent=2),encoding='utf-8')
    (output/'rejected.json').write_text(json.dumps(rejected,ensure_ascii=False,indent=2),encoding='utf-8')
    config=dict(path=str(output.resolve()),train='images/train',val='images/val',nc=104,names=names)
    (output/'data.yaml').write_text(yaml.safe_dump(config,allow_unicode=True,sort_keys=False),encoding='utf-8')
    summary=dict(source_counts=dict(source_counts),accepted_images=dict(Counter(r['split'] for r in records)),
                 polygons={s:sum(r['instances'] for r in records if r['split']==s) for s in ('train','val')},
                 rejection_reasons=dict(Counter(r['reason'].split('_class_')[0] for r in rejected)),
                 excluded=len(rejected),class_coverage={s:sum(c[s+'_images']>0 for c in classes) for s in ('train','val')},
                 source_revision=manifest['revision'],source_checkpoint_sha256=digest(CHECKPOINT),
                 resolutions={str(key):value for key,value in resolutions.items()},
                 min_class_conversion_iou=min(r['conversion_min_iou'] for r in records),
                 annotation_note='Official dataset labels; no local human review claimed. Connected components become instances; holes may be filled within the stated conversion tolerance.')
    (output/'summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    run(p.parse_args().output)
