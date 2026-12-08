"""Compare local dish classifiers and a verified food region model on four meals.
Classification and segmentation remain separate; dish labels never create ingredients.
"""
import os
os.environ['HF_HUB_OFFLINE']='1'
from pathlib import Path
os.environ.setdefault('YOLO_CONFIG_DIR',str(Path(__file__).resolve().parent/'config'))
import argparse,json,time
import numpy as np
from PIL import Image,ImageDraw
import torch
from torch import nn
from torchvision import models,transforms
from safetensors.torch import load_file
from transformers import AutoImageProcessor,AutoModelForImageClassification
from ultralytics import YOLO
IMAGES=['repas_test.png.jpg','photo_test2.png','repas_test3.png','repas_test4.png']
BASELINES=['predictions.json','test2/predictions.json','test3/predictions.json','test4/predictions.json']

def clean_info(info):
 if any(info.get(k) for k in ['missing_keys','unexpected_keys','mismatched_keys','error_msgs']):raise RuntimeError(info)
 return info

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--output',type=Path,default=Path('results/architecture_eval'))
 p.add_argument('--segment-model',type=Path,default=Path('models/yolov8_foodseg/yolov8_foodseg103.pt'));p.add_argument('--segment-name',default='yolov8_foodseg');p.add_argument('--device',default='cuda:0');p.add_argument('--stage',choices=['classify','segment','all'],default='all')
 a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);torch.set_num_threads(4)
 if a.stage in ['all','classify']:
  for name in ['dish_vit_food101','dish_efficientnet_food101']:
   folder=Path('models')/name;config=json.loads((folder/'config.json').read_text())
   labels={int(k):v for k,v in config['id2label'].items()};assert len(labels)==101
   if name=='dish_vit_food101':
    model,info=AutoModelForImageClassification.from_pretrained(folder,local_files_only=True,output_loading_info=True);clean_info(info)
    processor=AutoImageProcessor.from_pretrained(folder,local_files_only=True,use_fast=False)
    assert model.classifier.out_features==101
    def prepare(image): return {k:v.to(a.device) for k,v in processor(images=image,return_tensors='pt').items()}
    def forward(inputs):return model(**inputs).logits
    preprocessing=processor.to_dict()
   else:
    model=models.efficientnet_b0(weights=None)
    model.classifier=nn.Sequential(nn.Dropout(.2,inplace=True),nn.Linear(1280,512),nn.SiLU(),nn.Dropout(.2),nn.Linear(512,101))
    state=load_file(str(folder/'model.safetensors'));model.load_state_dict(state,strict=True)
    assert state['classifier.4.weight'].shape==(101,512)
    info=dict(strict=True,missing_keys=[],unexpected_keys=[])
    transform=transforms.Compose([transforms.Resize(160),transforms.CenterCrop(128),transforms.ToTensor(),transforms.Normalize([.485,.456,.406],[.229,.224,.225])])
    def prepare(image):return transform(image).unsqueeze(0).to(a.device)
    def forward(inputs):return model(inputs)
    preprocessing=dict(resize_short_edge=160,center_crop=128,normalization='ImageNet',source='author README')
   model=model.to(a.device).eval()
   check=dict(head_outputs=101,classes=labels,loading=info,device=str(next(model.parameters()).device),torch=torch.__version__,gpu=torch.cuda.get_device_name(0) if a.device.startswith('cuda') else None,preprocessing=preprocessing)
   target=a.output/name;target.mkdir(exist_ok=True);(target/'model_check.json').write_text(json.dumps(check,indent=2),encoding='utf-8')
   for index,file in enumerate(IMAGES,1):
    destination=target/f'test{index}';destination.mkdir(exist_ok=True)
    image=Image.open(Path('images')/file).convert('RGB');inputs=prepare(image)
    with torch.inference_mode():
     forward(inputs);(torch.cuda.synchronize() if a.device.startswith('cuda') else None);start=time.perf_counter();logits=forward(inputs);(torch.cuda.synchronize() if a.device.startswith('cuda') else None);elapsed=time.perf_counter()-start
     probabilities=logits.softmax(-1)[0].cpu().numpy()
    ranked=sorted([dict(class_id=i,name=labels[i],score=float(probabilities[i])) for i in labels],key=lambda x:x['score'],reverse=True)
    baseline=json.loads((Path('results/segformer_prem')/BASELINES[index-1]).read_text(encoding='utf-8'))
    combined=dict(image=file,device=check['device'],classification=ranked,forward_seconds=elapsed,
      top1=ranked[0],top5=ranked[:5],margin=ranked[0]['score']-ranked[1]['score'],
      ingredient_segmentation=dict(source=str(Path('results/segformer_prem')/BASELINES[index-1]),regions=baseline['regions']),
      note='Global dish and visible ingredient evidence are independent. Food101 is closed-set; top1 may be wrong or out-of-vocabulary. No hidden ingredients inferred.')
    (destination/'predictions.json').write_text(json.dumps(combined,indent=2),encoding='utf-8')
    thumb=image.copy();thumb.thumbnail((900,650));canvas=Image.new('RGB',(max(900,thumb.width),thumb.height+150),'white');canvas.paste(thumb,(0,0));draw=ImageDraw.Draw(canvas)
    for j,item in enumerate(ranked[:5]):draw.text((10,thumb.height+8+j*25),f"{j+1}. {item['name']} | softmax {item['score']:.4f}",fill='black')
    canvas.save(destination/'dish_top5.jpg');print(name,f'test{index}',ranked[:3],flush=True)
   del model;torch.cuda.empty_cache()
 if a.stage in ['all','segment']:
  model=YOLO(str(a.segment_model))
  head=model.model.model[-1]
  target=a.output/a.segment_name;target.mkdir(exist_ok=True)
  check=dict(task=model.task,head=type(head).__name__,nc=head.nc,classes=model.names)
  (target/'model_check.json').write_text(json.dumps(check,indent=2),encoding='utf-8');print('YOLO ACTUAL',check,flush=True)
  for index,file in enumerate(IMAGES,1):
   destination=target/f'test{index}';destination.mkdir(exist_ok=True)
   r=model.predict(str(Path('images')/file),device=a.device,conf=.25,imgsz=640,retina_masks=True,verbose=False)[0]
   r.save(filename=str(destination/'annotated.jpg'));entries=[]
   for j,b in enumerate(r.boxes):
    e=dict(class_id=int(b.cls),name=r.names[int(b.cls)],score=float(b.conf),box_xyxy=b.xyxy[0].cpu().tolist())
    if r.masks is not None:
     mask=(r.masks.data[j].cpu().numpy()>.5).astype('uint8')*255;Image.fromarray(mask).save(destination/f'mask_{j:02d}.png');e['mask_file']=f'mask_{j:02d}.png';e['area_pixels']=int((mask>0).sum())
    entries.append(e)
   output=dict(image=file,task=model.task,device=str(next(model.predictor.model.model.parameters()).device),classes=model.names,detections=entries,speed_ms=r.speed)
   (destination/'predictions.json').write_text(json.dumps(output,indent=2),encoding='utf-8');print('YOLO',index,[(e['name'],round(e['score'],4)) for e in entries],flush=True)
if __name__=='__main__':main()
