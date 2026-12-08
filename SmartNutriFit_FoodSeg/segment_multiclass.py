"""Offline mult iclass semantic segmentation; no nutritional estimation."""
import os
os.environ['HF_HUB_OFFLINE']='1'
import argparse,json,time,hashlib
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import torch
import torch.nn.functional as F
from transformers import SegformerForSemanticSegmentation,SegformerImageProcessor

def main():
 p=argparse.ArgumentParser()
 p.add_argument('--image',type=Path,required=True)
 p.add_argument('--model',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True)
 p.add_argument('--device',default='cuda:0')
 p.add_argument('--min-area',type=float,default=0.001,help='Fraction of image for overlay display only')
 a=p.parse_args(); a.output.mkdir(parents=True,exist_ok=True)
 image=Image.open(a.image).convert('RGB'); w,h=image.size
 model,info=SegformerForSemanticSegmentation.from_pretrained(a.model,local_files_only=True,output_loading_info=True)
 if any(info.get(k) for k in ['missing_keys','unexpected_keys','mismatched_keys','error_msgs']): raise RuntimeError(info)
 assert model.decode_head.classifier.out_channels==len(model.config.id2label)==104
 processor=SegformerImageProcessor.from_pretrained(a.model,local_files_only=True)
 model=model.to(a.device).eval()
 inputs={k:v.to(a.device) for k,v in processor(images=image,return_tensors='pt').items()}
 with torch.inference_mode():
  model(**inputs)
  if a.device.startswith('cuda'): torch.cuda.synchronize()
  started=time.perf_counter(); logits=model(**inputs).logits
  if a.device.startswith('cuda'): torch.cuda.synchronize()
  elapsed=time.perf_counter()-started
  logits=F.interpolate(logits,size=(h,w),mode='bilinear',align_corners=False)
  scores,labels=logits.softmax(dim=1).max(dim=1)
 labels=labels[0].cpu().numpy().astype('uint8'); scores=scores[0].cpu().numpy()
 Image.fromarray(labels).save(a.output/'class_ids.png')
 np.save(a.output/'pixel_scores.npy',scores)
 overlay=np.array(image).copy(); entries=[]
 for cid in np.unique(labels):
  mask=labels==cid; count=int(mask.sum()); name=model.config.id2label[int(cid)].strip()
  entry=dict(class_id=int(cid),name=name,area_pixels=count,area_fraction=count/(w*h),mean_pixel_softmax=float(scores[mask].mean()),displayed=bool(cid!=0 and count/(w*h)>=a.min_area))
  if cid!=0:
   file=f'class_{cid:03d}.png'; Image.fromarray(mask.astype('uint8')*255).save(a.output/file); entry['mask_file']=file
  if entry['displayed']:
   color=np.array([(int(cid)*73+40)%256,(int(cid)*131+80)%256,(int(cid)*193+120)%256])
   overlay[mask]=(0.55*overlay[mask]+0.45*color).astype('uint8')
  entries.append(entry)
 out=Image.fromarray(overlay); draw=ImageDraw.Draw(out)
 y=5
 for e in entries:
  if e['displayed']:
   text=f"{e['class_id']}: {e['name']} | mean pixel score {e['mean_pixel_softmax']:.3f}"
   draw.rectangle((3,y-2,500,y+15),fill='white'); draw.text((5,y),text,fill='black'); y+=20
 out.save(a.output/'annotated.png')
 report=dict(model=str(a.model.resolve()),image=str(a.image.resolve()),device=str(next(model.parameters()).device),gpu=torch.cuda.get_device_name(0) if a.device.startswith('cuda') else None,torch=torch.__version__,num_output_channels=model.decode_head.classifier.out_channels,classes=model.config.id2label,loading_info=info,processor=processor.to_dict(),inference_seconds=elapsed,regions=entries,note='Semantic classes, not instances. Scores are uncalibrated mean pixel softmax, not object confidence. No class remapping.')
 (a.output/'predictions.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
 print('DEVICE',report['device'],'HEAD',report['num_output_channels'],'STRICT LOAD',info,flush=True)
 for e in entries:
  if e['displayed']: print(e,flush=True)
if __name__=='__main__': main()
