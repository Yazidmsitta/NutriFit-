"""Create original and avocado annotation contact sheets from the dataset."""
from pathlib import Path
import csv
import json
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
import yaml

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'training_foodseg/foodseg103_yolo_v2'
OUTPUT = ROOT/'training_foodseg/runs/dataset_audit/avocado_inspection'


def main():
    config = yaml.safe_load((DATA/'data.yaml').read_text(encoding='utf-8'))
    ids = [int(cid) for cid,name in config['names'].items() if name.strip().lower() == 'avocado']
    if len(ids) != 1:
        raise ValueError('Classe avocado absente ou ambiguë.')
    cid = ids[0]
    base = Path(config['path'])
    if not base.is_absolute():
        base = DATA/base
    OUTPUT.mkdir(parents=True, exist_ok=False)
    (OUTPUT/'details').mkdir()
    items = []
    for label in sorted((base/'labels/train').glob('*.txt')):
        polygons = []
        for line in label.read_text().splitlines():
            fields = line.split()
            if fields and int(fields[0]) == cid:
                polygons.append(np.array([float(v) for v in fields[1:]]).reshape(-1,2))
        if not polygons:
            continue
        images = [p for p in (base/config['train']).glob(label.stem+'.*') if p.suffix.lower() in ('.png','.jpg','.jpeg')]
        if len(images) != 1:
            raise ValueError(f'Image absente ou ambiguë {label}')
        items.append((images[0], polygons))
    if not items:
        raise ValueError('Aucune image avocado.')
    font_path = Path('C:/Windows/Fonts/segoeui.ttf')
    font = ImageFont.truetype(str(font_path), 22) if font_path.exists() else ImageFont.load_default()
    size, footer, columns = 420, 68, 5
    rows = math.ceil(len(items)/columns)
    sheets = {kind:Image.new('RGB',(columns*size,rows*(size+footer)),(240,245,242))
              for kind in ('originales','annotations')}
    index = []
    pages = []
    for number,(image_path,polygons) in enumerate(items):
        with Image.open(image_path) as source:
            original = source.convert('RGB')
        overlay = np.array(original)
        for polygon in polygons:
            points = np.rint(polygon*[original.width,original.height]).astype(np.int32)
            # Draw the labels without covering their interiors with a filled mask.
            cv2.polylines(overlay,[points],True,(255,20,170),max(1,round(min(original.size)/250)))
        annotated = Image.fromarray(overlay)
        annotated.save(OUTPUT/'details'/image_path.name)
        variants = dict(originales=original,annotations=annotated)
        for kind,image in variants.items():
            thumb = ImageOps.contain(image,(size-12,size-12),Image.Resampling.LANCZOS)
            x=(number%columns)*size+(size-thumb.width)//2
            y=(number//columns)*(size+footer)+(size-thumb.height)//2
            sheets[kind].paste(thumb,(x,y))
            draw=ImageDraw.Draw(sheets[kind])
            draw.text(((number%columns)*size+10,(number//columns)*(size+footer)+size),
                      f'{number+1:02d}  {image_path.name}',font=font,fill=(20,50,40))
            draw.text(((number%columns)*size+10,(number//columns)*(size+footer)+size+28),
                      f'{len(polygons)} région(s) · {original.width} × {original.height}',font=font,fill=(65,90,80))
        index.append(dict(number=number+1,image=str(image_path),regions=len(polygons),
                          annotated=str((OUTPUT/'details'/image_path.name).resolve())))
    for kind,sheet in sheets.items():
        sheet.save(OUTPUT/f'planche_{kind}.png')
        # Four-image pages retain greater detail at normal viewing size.
        for start in range(0,len(items),4):
            page=Image.new('RGB',(1200,1320),'white')
            for offset,(image_path,polygons) in enumerate(items[start:start+4]):
                with Image.open(image_path if kind=='originales' else OUTPUT/'details'/image_path.name) as im:
                    thumb=ImageOps.contain(im.convert('RGB'),(590,600))
                x=(offset%2)*600+(600-thumb.width)//2
                y=(offset//2)*660+(600-thumb.height)//2
                page.paste(thumb,(x,y))
                ImageDraw.Draw(page).text(((offset%2)*600+12,(offset//2)*660+610),
                      f'{start+offset+1:02d} {image_path.name}',font=font,fill='black')
            page.save(OUTPUT/f'{kind}_{start//4+1:02d}.jpg',quality=95)
    (OUTPUT/'index.json').write_text(json.dumps(dict(class_id=cid,images=index),ensure_ascii=False,indent=2),encoding='utf-8')
    print('Class',cid,'images',len(items),'polygons',sum(len(p) for _,p in items))
    print(OUTPUT)


if __name__=='__main__':
    main()
