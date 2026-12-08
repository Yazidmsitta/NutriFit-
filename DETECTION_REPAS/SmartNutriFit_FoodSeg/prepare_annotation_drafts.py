"""Prepare assistant proposals for regression photos 1–5. Never export training labels."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import uuid

import cv2
import numpy as np
from PIL import Image, ImageDraw
from annotation_masks_105 import WORK, PHOTOS, CLASSES, encode_labels, validate_polygon

NOTES = {
    1: 'Poisson #4 retiré. Citron #5 reclassé en pomme de terre et gardé séparé. Bordures steak, pomme de terre et carotte recalées localement. Garniture #1 : contour revu, identité et petits fragments à confirmer.',
    2: 'Poulet, riz et brocoli conservés. Chevauchements réels résolus. Petites herbes sur le riz à confirmer selon le périmètre.',
    3: 'Décisions humaines reprises : avocat, pain et deux œufs. Masque couvrant les deux œufs séparé à partir de la géométrie du masque inférieur. Vérifier la séparation et les bordures. Herbes et brocoli retirés selon la revue.',
    4: 'Pain et frites repris. Fromage et feuille verte visibles ajoutés par sélection de couleur dans une zone contrôlée. Vérifier les contours du fromage et de la feuille, ainsi que la fine bordure de viande non annotée.',
    5: 'Quatre aliments principaux et citron conservés. Vin retiré suivant la dernière validation. Herbes hors assiette écartées du périmètre. Confirmer l’identité de la garniture sur le riz et revoir les bords.',
}


def load_regions(test):
    folder = Path('results/pipeline_v1') / f'test{test}'
    prediction = json.loads((folder / 'predictions.json').read_bytes())
    photo = PHOTOS[f'test{test}']
    path = WORK / photo['image']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == photo['sha256'] == prediction['image']['sha256']
    image = cv2.imread(str(path))
    masks = {}
    for item in prediction['visible_ingredients']['instances']:
        mask = cv2.imread(str(folder / item['mask_file']), cv2.IMREAD_GRAYSCALE)
        assert mask.shape == image.shape[:2] and int(np.count_nonzero(mask)) == item['mask_area_pixels']
        masks[item['id']] = mask > 0
    return image, masks


def refine(image, mask, radius=3):
    """Re-evaluate only a narrow strip around the existing edge."""
    x,y,w,h = cv2.boundingRect(mask.astype('uint8'))
    pad = radius + 6
    x0,y0=max(0,x-pad),max(0,y-pad)
    x1,y1=min(mask.shape[1],x+w+pad),min(mask.shape[0],y+h+pad)
    cropped = mask[y0:y1,x0:x1].astype('uint8')
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*radius+1,2*radius+1))
    inside = cv2.erode(cropped,kernel).astype(bool)
    outside = ~cv2.dilate(cropped,kernel).astype(bool)
    if not inside.any() or not outside.any():
        return mask
    seeds = np.where(cropped,cv2.GC_PR_FGD,cv2.GC_PR_BGD).astype('uint8')
    seeds[inside] = cv2.GC_FGD
    seeds[outside] = cv2.GC_BGD
    cv2.grabCut(image[y0:y1,x0:x1].copy(),seeds,None,np.zeros((1,65)),np.zeros((1,65)),1,cv2.GC_INIT_WITH_MASK)
    result = mask.copy()
    result[y0:y1,x0:x1] = (seeds == cv2.GC_FGD) | (seeds == cv2.GC_PR_FGD)
    if np.count_nonzero(result ^ mask) > .10 * np.count_nonzero(mask):
        return mask
    return result


def color_region(image, points, lower, upper):
    region = np.zeros(image.shape[:2],np.uint8)
    cv2.fillPoly(region,[np.array(points,np.int32)],1)
    hsv = cv2.cvtColor(image,cv2.COLOR_BGR2HSV)
    selected = cv2.inRange(hsv,lower,upper) & (region*255)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(5,5))
    selected = cv2.morphologyEx(selected,cv2.MORPH_CLOSE,kernel)
    return (selected > 0) & (region > 0)


def proposals(test, image, masks):
    def item(index, class_id, refine_edge=False):
        return class_id, refine(image,masks[index]) if refine_edge else masks[index], f'YOLO #{index}' + (' · bordure GrabCut' if refine_edge else '')
    if test == 1:
        steak_limit = np.zeros(image.shape[:2],np.uint8)
        cv2.fillPoly(steak_limit,[np.array([(401,160),(542,150),(689,175),(697,393),(655,397),(620,410),(570,407),(527,394),(492,366),(450,345),(401,300)],np.int32)],1)
        steak = refine(image,masks[3]) & (steak_limit > 0)
        return [item(1,89,True),item(5,70,True),item(0,70,True),item(2,84,True),(46,steak,'YOLO #3 · bordure GrabCut et retrait du débordement inférieur') ]
    if test == 2:
        return [item(0,87),item(2,48),item(1,66)]
    if test == 3:
        # The human-selected #2 covers both eggs. #7 supplies a lower-egg guide only.
        lower = masks[2] & masks[7] & ~masks[0]
        count, ids, components, _ = cv2.connectedComponentsWithStats(lower.astype('uint8'))
        assert count>1
        lower = ids == (1 + int(np.argmax(components[1:,cv2.CC_STAT_AREA])))
        avocado = refine(image,masks[6])
        avocado[:,:500] = False
        count, ids, components, _ = cv2.connectedComponentsWithStats(avocado.astype('uint8'))
        assert count>1
        avocado = ids == (1 + int(np.argmax(components[1:,cv2.CC_STAT_AREA])))
        return [item(0,24), (24,lower,'Œuf inférieur isolé du masque #2 avec le repère #7'),item(1,58),(28,avocado,'YOLO #6 reclassé · garniture adjacente retirée')]
    if test == 4:
        assert image.shape[:2] == (1255,1845)
        cheese = color_region(image,[(268,570),(916,321),(977,425),(980,615),(938,721),(835,800),(678,850),(497,849),(344,796),(276,704)],(16,120,135),(45,255,255)) & ~masks[0]
        leaf = color_region(image,[(528,853),(580,840),(653,856),(686,912),(658,927),(591,919),(541,892)],(20,24,65),(100,255,255))
        return [item(0,58),(9,cheese,'Fromage visible · couleur dans zone contrôlée'),(80,leaf,'Feuille visible · couleur dans zone contrôlée'),item(1,3,True)]
    rice = masks[1] & ~masks[3]
    # Split at the garnish so neither simple polygon fills the interior hole.
    split_x = int(np.median(np.where(masks[3])[1]))
    left = rice.copy()
    right = rice.copy()
    left[:,split_x:] = False
    right[:,:split_x] = False
    return [item(3,89),item(4,37),item(0,87),item(2,84),item(6,54),
            (66,left,'YOLO #1 · partie gauche autour de la garniture'),
            (66,right,'YOLO #1 · partie droite autour de la garniture')]


def make_rows(image, regions):
    height,width = image.shape[:2]
    claimed = np.zeros((height,width),bool)
    rows = []
    stats = []
    for class_id, mask, source in regions:
        overlap = np.count_nonzero(mask & claimed)
        isolated = (mask & ~claimed).astype('uint8')
        claimed |= mask
        count, indices, components, _ = cv2.connectedComponentsWithStats(isolated)
        sizes = []
        for index in range(1,count):
            area = int(components[index,cv2.CC_STAT_AREA])
            if area < max(45,round(np.count_nonzero(mask)*.003)):
                continue
            part = (indices == index).astype('uint8')
            contours,_ = cv2.findContours(part,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
            if not contours:
                continue
            contour = max(contours,key=cv2.contourArea)
            # Match the underlying binary mask, including the cost of closing holes.
            for tolerance in (1.5,1.0,.75,.5):
                polygon = cv2.approxPolyDP(contour,tolerance,True)
                points = [[float(x)/width,float(y)/height] for x,y in polygon[:,0,:]]
                try:
                    validate_polygon(class_id,points)
                except ValueError:
                    continue
                approx = np.zeros_like(part)
                cv2.fillPoly(approx,[polygon],1)
                iou = np.count_nonzero(approx & part)/np.count_nonzero(approx | part)
                if iou >= .94:
                    rows.append(dict(class_id=class_id,points=points,proposal_source=source))
                    sizes.append(dict(vertices=len(points),pixels=area,iou_to_working_mask=round(iou,4)))
                    break
        stats.append(dict(class_id=class_id,name=CLASSES[str(class_id)],source=source,source_pixels=int(mask.sum()),
                          overlap_removed_pixels=int(overlap),components=sizes))
    encode_labels(rows)
    return rows,stats


def save_preview(image, rows, path):
    height,width=image.shape[:2]
    overlay=image.copy()
    colors=[]
    for i,row in enumerate(rows):
        color=tuple(int(x) for x in cv2.cvtColor(np.uint8([[[(i*37)%180,200,245]]]),cv2.COLOR_HSV2BGR)[0,0])
        poly=np.array([(round(x*width),round(y*height)) for x,y in row['points']],np.int32)
        cv2.fillPoly(overlay,[poly],color)
        colors.append((color,poly))
    result=cv2.addWeighted(image,.68,overlay,.32,0)
    for i,(color,poly) in enumerate(colors):
        cv2.polylines(result,[poly],True,color,max(2,width//600),cv2.LINE_AA)
        x,y=poly[np.argmin(poly[:,1])]
        cv2.putText(result,str(i+1),(int(x),int(y)+20),cv2.FONT_HERSHEY_SIMPLEX,.65,color,2,cv2.LINE_AA)
    photo=Image.fromarray(cv2.cvtColor(result,cv2.COLOR_BGR2RGB))
    photo.thumbnail((1200,850))
    panel=Image.new('RGB',(max(600,photo.width),photo.height+34+20*len(rows)),'white')
    panel.paste(photo,(0,0))
    draw=ImageDraw.Draw(panel)
    draw.text((8,photo.height+5),'Brouillon à vérifier',fill='black')
    for i,row in enumerate(rows):
        color,_=colors[i]
        y=photo.height+28+i*20
        draw.rectangle((8,y,20,y+12),fill=color[::-1])
        draw.text((28,y),f"{i+1}. {CLASSES[str(row['class_id'])]} · {len(row['points'])} sommets",fill='black')
    panel.save(path)


def main():
    cv2.setNumThreads(2)
    cv2.setRNGSeed(1)
    output = WORK/'proposals'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    output.mkdir(parents=True,exist_ok=False)
    prepared = []
    for test in range(1,6):
        name=f'test{test}'
        image,masks=load_regions(test)
        rows,stats=make_rows(image,proposals(test,image,masks))
        preview=output/f'{name}.png'
        save_preview(image,rows,preview)
        draft=WORK/'drafts'/f'{name}_{uuid.uuid4().hex}.json'
        record=dict(photo=name,image_sha256=PHOTOS[name]['sha256'],rows=rows,review_notes=NOTES[test],
                    status='assistant_proposal',reviewed=False,preview=str(preview.relative_to(WORK)),
                    human_review_sources=[r['source'] for r in PHOTOS[name]['human_reviews']])
        prepared.append((draft,record))
        (output/f'{name}_checks.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf-8')
        print(name,[(CLASSES[str(r['class_id'])],len(r['points'])) for r in rows],preview,flush=True)
        missing = [r['name'] for r in stats if not r['components']]
        if missing:
            raise ValueError(f'{name}: aucun polygone utilisable pour {missing}')
    for path,record in prepared:
        with path.open('x',encoding='utf-8') as file:
            json.dump(record,file,ensure_ascii=False,indent=2)
    print('Five draft files saved.',output,flush=True)


if __name__ == '__main__':
    main()
