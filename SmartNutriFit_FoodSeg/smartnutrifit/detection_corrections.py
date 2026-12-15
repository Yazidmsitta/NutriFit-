"""Local, image-byte-scoped manual detection exclusions. Never edit raw predictions."""
import hashlib,json,os,re,base64,zlib
from pathlib import Path
from threading import RLock
from uuid import uuid4
from datetime import datetime,timezone
import numpy as np
import cv2


def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def atomic_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    try:
        with temp.open('x',encoding='utf-8') as f:
            json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
            f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if temp.exists():temp.unlink()


class CorrectionStore:
    def __init__(self,directory):
        self.directory=Path(directory);self.lock=RLock()

    def load(self,image_sha256):
        if not re.fullmatch('[a-f0-9]{64}',image_sha256 or ''):
            raise ValueError('Empreinte de photo invalide.')
        path=self.directory/(image_sha256+'.json')
        if not path.exists():return dict(schema_version=1,matching_version=2,image_sha256=image_sha256,revision='',ignored=[])
        data=json.loads(path.read_text(encoding='utf-8'))
        if data.get('schema_version') not in (1,2) or data.get('image_sha256')!=image_sha256 or not isinstance(data.get('ignored'),list) or not isinstance(data.get('revision'),str) or not re.fullmatch('[a-f0-9]{32}',data['revision']):
            raise ValueError('Fichier de corrections invalide ; aucune correction appliquee.')
        if len(data['ignored']) > 1000:
            raise ValueError('Fichier de corrections trop volumineux.')
        for row in data['ignored']:
            if (not isinstance(row, dict) or not isinstance(row.get('class_id'), int)
                    or not 0 <= row['class_id'] < 104
                    or not re.fullmatch('[a-f0-9]{64}', row.get('mask_sha256', '') or '')
                    or not isinstance(row.get('shape'), list) or len(row['shape']) != 2
                    or not all(isinstance(n, int) and n > 0 for n in row['shape'])
                    or row['shape'][0] * row['shape'][1] > 16_000_000):
                raise ValueError('Selecteur de correction invalide.')
        return data

    def save(self,image_sha256,selectors,expected_revision):
        if len(selectors)>1000:raise ValueError('Trop de corrections.')
        with self.lock:
            previous=self.load(image_sha256)
            if previous['revision']!=expected_revision:
                raise ValueError('Corrections modifiees dans une autre analyse : rechargez la page avant de sauvegarder.')
            path=self.directory/(image_sha256+'.json')
            if path.exists():
                atomic_json(self.directory/'history'/image_sha256/(previous['revision']+'.json'),previous)
            data=dict(schema_version=1,matching_version=2,image_sha256=image_sha256,revision=uuid4().hex,
                      updated_at=datetime.now(timezone.utc).isoformat(),ignored=selectors,
                      scope='Exact uploaded image bytes; class, exact mask or conservative spatial matching; manual exclusions, not model predictions')
            atomic_json(path,data)
            return data


def mask_descriptor(mask):
    binary=np.ascontiguousarray(mask>0)
    signature=sha_bytes(str(tuple(binary.shape)).encode()+binary.tobytes())
    ys,xs=np.nonzero(binary)
    return dict(mask_sha256=signature,shape=list(binary.shape),area_px=int(binary.sum()),
        bbox_xyxy=[int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)] if xs.size else [0,0,0,0],
        centroid_xy=[float(xs.mean()),float(ys.mean())] if xs.size else [0.,0.],
        mask_encoding='zlib-packbits-v1',
        mask_data=base64.b64encode(zlib.compress(np.packbits(binary.reshape(-1)).tobytes())).decode('ascii'))


def decode_mask(row):
    if row.get('mask_encoding')!='zlib-packbits-v1':return None
    shape=row['shape'];expected=(shape[0]*shape[1]+7)//8
    encoded=row.get('mask_data','')
    if not isinstance(encoded,str) or len(encoded)>3_000_000:raise ValueError('Masque de correction trop volumineux.')
    try:
        payload=base64.b64decode(encoded,validate=True)
        stream=zlib.decompressobj();raw=stream.decompress(payload,expected+1)
    except (ValueError,zlib.error) as error:
        raise ValueError('Masque de correction illisible.') from None
    if len(raw)!=expected or not stream.eof or stream.unused_data:raise ValueError('Masque de correction invalide.')
    binary=np.unpackbits(np.frombuffer(raw,dtype=np.uint8))[:shape[0]*shape[1]].reshape(shape).astype(bool)
    if sha_bytes(str(tuple(binary.shape)).encode()+np.ascontiguousarray(binary).tobytes())!=row['mask_sha256']:
        raise ValueError('Empreinte du masque de reference incorrecte.')
    return binary


def candidates(prediction,data):
    result=[]
    source=Path(prediction)/'predictions.json'
    provenance=json.loads(source.read_text(encoding='utf-8')).get('models',{}).get('yolo',{}).get('sha256') if source.is_file() else None
    for index,row in enumerate(data['instances']):
        path=(Path(prediction)/row['mask_file']).resolve()
        if not path.is_relative_to(Path(prediction).resolve()):raise ValueError('Chemin de masque invalide.')
        mask=cv2.imread(str(path),0)
        if mask is None:raise ValueError('Masque de segmentation introuvable.')
        result.append(dict(index=index,class_id=int(row['class_id']),name=row['name'],reference_model_sha256=provenance,**mask_descriptor(mask)))
    return result


def spatial_match(selector,candidate):
    if selector['class_id']!=candidate['class_id'] or selector['shape']!=candidate['shape']:return None
    a,b=decode_mask(selector),decode_mask(candidate)
    if a is None or b is None or not a.any() or not b.any():return None
    common=int(np.count_nonzero(a&b));area_a=int(a.sum());area_b=int(b.sum())
    ys,xs=np.nonzero(a);aa=[xs.min(),ys.min(),xs.max()+1,ys.max()+1];ca=np.array([xs.mean(),ys.mean()])
    ys,xs=np.nonzero(b);bb=[xs.min(),ys.min(),xs.max()+1,ys.max()+1];cb=np.array([xs.mean(),ys.mean()])
    box_common=max(0,min(aa[2],bb[2])-max(aa[0],bb[0]))*max(0,min(aa[3],bb[3])-max(aa[1],bb[1]))
    box_a=(aa[2]-aa[0])*(aa[3]-aa[1]);box_b=(bb[2]-bb[0])*(bb[3]-bb[1])
    iou=common/max(1,area_a+area_b-common);coverage=min(common/area_a,common/area_b)
    box_iou=float(box_common/max(1,box_a+box_b-box_common));ratio=min(area_a,area_b)/max(area_a,area_b)
    shift=float(np.linalg.norm(ca-cb)/max(1,np.hypot(aa[2]-aa[0],aa[3]-aa[1])))
    evidence=dict(mask_iou=iou,mutual_coverage=coverage,bbox_iou=box_iou,area_ratio=ratio,normalized_centroid_shift=shift)
    if iou>=.85 and coverage>=.90 and box_iou>=.85 and ratio>=.80 and shift<=.08:
        return evidence
    return None


def resolve_detailed(selectors,available):
    proposed=[];unmatched=[];diagnostics=[]
    for position,selector in enumerate(selectors):
        exact=[r for r in available if r['class_id']==selector.get('class_id') and r['mask_sha256']==selector.get('mask_sha256') and r['shape']==selector.get('shape')]
        if len(exact)==1:
            proposed.append((position,exact[0]['index'],selector,dict(method='exact_mask',mask_iou=1.)))
            continue
        if len(exact)>1:
            unmatched.append(selector);diagnostics.append(dict(selector=position,status='ambiguous_exact_masks'));continue
        spatial=[]
        for candidate in available:
            evidence=spatial_match(selector,candidate)
            if evidence:spatial.append((candidate,evidence))
        # More than one eligible region is a real ambiguity; never choose by confidence.
        if len(spatial)==1:
            candidate,evidence=spatial[0];proposed.append((position,candidate['index'],selector,dict(method='spatial_mask_and_box',**evidence)))
        else:
            unmatched.append(selector);diagnostics.append(dict(selector=position,status='ambiguous_spatial' if spatial else 'no_spatial_match',eligible_indices=[r['index'] for r,_ in spatial]))
    counts={index:sum(p[1]==index for p in proposed) for _,index,_,_ in proposed};ignored=set()
    for position,index,selector,evidence in proposed:
        if counts[index]!=1:
            unmatched.append(selector);diagnostics.append(dict(selector=position,status='conflicting_saved_selectors',candidate_index=index))
        else:
            ignored.add(index);diagnostics.append(dict(selector=position,status='applied',candidate_index=index,**evidence))
    return ignored,unmatched,diagnostics


def resolve(selectors,available):
    ignored,unmatched,_=resolve_detailed(selectors,available)
    return ignored,unmatched


def recover_legacy(selectors,image_sha256,jobs):
    """Recover old masks only from an exact old signature AND the exact uploaded file hash."""
    result=list(selectors);pending={i for i,x in enumerate(result) if 'mask_data' not in x}
    if not pending:return result,0
    for info in sorted(Path(jobs).glob('*/source_image.json')):
        source=json.loads(info.read_text(encoding='utf-8'))
        if source.get('upload_sha256')!=image_sha256:continue
        prediction=info.parent/'prediction';path=prediction/'predictions.json'
        if not path.is_file():continue
        payload=json.loads(path.read_text(encoding='utf-8'))
        old=candidates(prediction,payload['visible_ingredients'])
        for i in list(pending):
            row=result[i]
            matches=[x for x in old if x['class_id']==row['class_id'] and x['mask_sha256']==row['mask_sha256'] and x['shape']==row['shape']]
            if matches:
                result[i]={k:v for k,v in matches[0].items() if k!='index'}
                result[i]['reference_job']=info.parent.name
                result[i]['reference_model_sha256']=payload.get('models',{}).get('yolo',{}).get('sha256')
                pending.remove(i)
        if not pending:break
    return result,sum('mask_data' not in a and 'mask_data' in b for a,b in zip(selectors,result))


def selectors_for(indices,available):
    return [{k:v for k,v in r.items() if k!='index'} for r in available if r['index'] in indices]


def prepare_selection(job,prediction,data,form,store,posted=False):
    job=Path(job);source_path=job/'source_image.json';identity=None
    if source_path.is_file():
        source=json.loads(source_path.read_text(encoding='utf-8'))
        identity=source['upload_sha256']
        if sha_bytes((job/'photo.png').read_bytes())!=source['processed_sha256']:
            raise ValueError('La photo de cette analyse a change ; reimportez-la avant correction.')
    entry=store.load(identity) if identity else dict(revision='',ignored=[])
    if (posted and form.get('action') in ('save_corrections', 'reset_corrections')
            and 'corrections_revision' in form and form['corrections_revision'] != entry['revision']):
        raise ValueError('Corrections modifiees dans une autre analyse : rechargez la page avant de sauvegarder.')
    if identity and any('mask_data' not in x for x in entry['ignored']):
        entry['ignored'],_ = recover_legacy(entry['ignored'],identity,job.parent)
    available=candidates(prediction,data)
    saved_indices,unmatched,matching=resolve_detailed(entry['ignored'],available)
    ignored=set(saved_indices);draft=job/'detection_corrections_draft.json'
    if draft.is_file():
        prior=json.loads(draft.read_text(encoding='utf-8'))
        if prior.get('base_revision')==entry['revision'] and prior.get('image_sha256')==identity:
            # Indices are only job-local; persistent matching never relies on them.
            if prior.get('candidate_signatures')==available:ignored=set(prior.get('ignored_indices',[]))
    reset=posted and form.get('action')=='reset_corrections'
    if reset:
        ignored.clear()
    elif posted:
        if form.get('detection_controls')=='yes':
            ignored={r['index'] for r in available if form.get(f"ignore-detection-{r['index']}")=='yes'}
        for portion in data['portions']:
            field='class-'+portion['id']
            if field in form and form[field]=='':
                ignored.update(portion['region_indices'])
                # Represent exclusion by checked boxes; keep the original class selectable for easy restoration.
                form[field]=str(portion['class_id'])
    state=dict(image_sha256=identity,revision=entry['revision'],available=available,
               ignored_indices=sorted(ignored),saved_indices=sorted(saved_indices),unmatched=unmatched,matching_diagnostics=matching,
               selectors=selectors_for(ignored,available),reset=reset)
    if posted:
        atomic_json(draft,dict(image_sha256=identity,base_revision=entry['revision'],
                    candidate_signatures=available,ignored_indices=sorted(ignored)))
    return state


def save_selection(job,state,store,expected_revision):
    if not state['image_sha256']:
        raise ValueError('Cette ancienne analyse ne conserve pas les octets importes. Reimportez la photo avant de memoriser ses corrections.')
    previous=store.load(state['image_sha256'])
    # Keep pending unmatched selectors when editing a different matched region. Explicit reset clears all.
    selectors=state['selectors']+([] if state['reset'] else state['unmatched'])
    entry=store.save(state['image_sha256'],selectors,expected_revision)
    state['revision']=entry['revision'];state['saved_indices']=state['ignored_indices'][:]
    atomic_json(Path(job)/'detection_corrections_draft.json',dict(image_sha256=state['image_sha256'],
                base_revision=entry['revision'],candidate_signatures=state['available'],ignored_indices=state['ignored_indices']))
    return entry
