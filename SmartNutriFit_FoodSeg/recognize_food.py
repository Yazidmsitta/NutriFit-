"""YOLO generic segmentation + local 75-ingredient ConvNeXt classifier.
Architecture adapted from Alas-V/ConvNeXt-Food-CLF-75/model.py (Apache-2.0).
No remote code execution, pretrained backbone download, or nutritional calculation.
"""
import argparse,hashlib,json,os
from pathlib import Path
os.environ.setdefault('YOLO_CONFIG_DIR',str(Path(__file__).resolve().parent/'config'))
import numpy as np
from PIL import Image,ImageDraw
import torch
from torch import nn
from torchvision import transforms
import timm
from ultralytics import YOLO

class ChannelAttention(nn.Module):
 def __init__(self,c):
  super().__init__(); self.avg_pool=nn.AdaptiveAvgPool2d(1); self.max_pool=nn.AdaptiveMaxPool2d(1)
  self.mlp=nn.Sequential(nn.Conv2d(c,c//16,1,bias=False),nn.ReLU(inplace=True),nn.Conv2d(c//16,c,1,bias=False)); self.sigmoid=nn.Sigmoid()
 def forward(self,x): return self.sigmoid(self.mlp(self.avg_pool(x))+self.mlp(self.max_pool(x)))*x
class SpatialAttention(nn.Module):
 def __init__(self):
  super().__init__(); self.conv=nn.Conv2d(2,1,7,padding=3,bias=False); self.sigmoid=nn.Sigmoid()
 def forward(self,x): return self.sigmoid(self.conv(torch.cat([x.mean(1,keepdim=True),x.max(1,keepdim=True)[0]],1)))*x
class CBAM(nn.Module):
 def __init__(self,c):
  super().__init__(); self.channel_attention=ChannelAttention(c); self.spatial_attention=SpatialAttention()
 def forward(self,x): return self.spatial_attention(self.channel_attention(x))
class GeM(nn.Module):
 def __init__(self): super().__init__(); self.p=nn.Parameter(torch.ones(1)*3); self.eps=1e-6
 def forward(self,x): return x.clamp(min=self.eps).pow(self.p).mean([2,3]).pow(1/self.p)
class CustomHead(nn.Module):
 def __init__(self,c,n):
  super().__init__(); self.cbam=CBAM(c); self.pool=GeM(); self.fc1=nn.Linear(c,512); self.act=nn.GELU(); self.dropout=nn.Dropout(0.3); self.fc2=nn.Linear(512,n)
 def forward(self,x): return self.fc2(self.dropout(self.act(self.fc1(self.pool(self.cbam(x))))))

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--image',type=Path,required=True); p.add_argument('--segmenter',type=Path,default=Path('best.pt'))
 p.add_argument('--classifier',type=Path,default=Path('models/convnext_food75/checkpoint.pth.tar'))
 p.add_argument('--output',type=Path,required=True); p.add_argument('--device',default='cuda:0')
 p.add_argument('--crop-mode',choices=['bbox','masked'],default='bbox')
 p.add_argument('--threshold',type=float,default=0.5); p.add_argument('--conf',type=float,default=0.25)
 a=p.parse_args(); a.output.mkdir(parents=True,exist_ok=True)
 checkpoint=torch.load(a.classifier,map_location='cpu',weights_only=True)
 labels=checkpoint['ingredient_list']; assert len(labels)==75 and len(set(labels))==75
 classifier=timm.create_model('convnext_tiny',pretrained=False)
 classifier.head=CustomHead(classifier.head.fc.in_features,len(labels))
 classifier.load_state_dict(checkpoint['model_state_dict'],strict=True)
 assert classifier.head.fc2.out_features==75
 classifier=classifier.to(a.device).eval()
 transform=transforms.Compose([transforms.Resize((640,640)),transforms.ToTensor(),transforms.Normalize([.485,.456,.406],[.229,.224,.225])])
 image=Image.open(a.image).convert('RGB'); rgb=np.array(image)
 def predict(crop):
  with torch.inference_mode(): probabilities=classifier(transform(crop).unsqueeze(0).to(a.device)).sigmoid()[0].cpu().numpy()
  ranking=sorted([dict(name=name,score=float(probabilities[i])) for i,name in enumerate(labels)],key=lambda x:x['score'],reverse=True)
  return dict(accepted=[x for x in ranking if x['score']>=a.threshold],top5=ranking[:5],all_scores={name:float(probabilities[i]) for i,name in enumerate(labels)})
 full=predict(image)
 yolo=YOLO(str(a.segmenter)); r=yolo.predict(str(a.image),device=a.device,conf=a.conf,imgsz=640,retina_masks=True,verbose=False)[0]
 if r.masks is None: raise RuntimeError('No segmentation masks')
 draw_image=rgb.copy(); entries=[]
 for i,box in enumerate(r.boxes):
  mask=r.masks.data[i].cpu().numpy()>0.5
  x1,y1,x2,y2=np.floor(box.xyxy[0].cpu().numpy()).astype(int); x1=max(0,x1);y1=max(0,y1);x2=min(image.width,x2+1);y2=min(image.height,y2+1)
  crop_array=rgb.copy()
  if a.crop_mode=='masked': crop_array[~mask]=[124,116,104]
  crop=Image.fromarray(crop_array[y1:y2,x1:x2]); crop.save(a.output/f'crop_{i:02d}.png')
  mask_file=f'mask_{i:02d}.png'; Image.fromarray(mask.astype('uint8')*255).save(a.output/mask_file)
  pred=predict(crop)
  entry=dict(id=i,segmentation_name=r.names[int(box.cls)],segmentation_score=float(box.conf),box_xyxy=[int(v) for v in [x1,y1,x2,y2]],mask_file=mask_file,crop_file=f'crop_{i:02d}.png',**pred)
  entries.append(entry)
  color=np.array([(i*73+90)%256,(i*131+70)%256,(i*193+40)%256]); draw_image[mask]=(0.65*draw_image[mask]+0.35*color).astype('uint8')
  print(i,'accepted',pred['accepted'],'top3',pred['top5'][:3],flush=True)
 # Footer avoids obscuring the source image and preserves the old annotation.
 canvas=Image.new('RGB',(max(1000,image.width),image.height+30*(len(entries)+2)),'white');canvas.paste(Image.fromarray(draw_image),(0,0)); draw=ImageDraw.Draw(canvas)
 for j,e in enumerate(entries):
  text=', '.join(f"{v['name']} {v['score']:.3f}" for v in e['accepted']) or 'unknown (no class above threshold)'
  draw.text((10,image.height+10+j*30),f"#{e['id']}: {text}",fill='black');draw.text((e['box_xyxy'][0],e['box_xyxy'][1]),f"#{e['id']}",fill='white',stroke_width=2,stroke_fill='black')
 canvas.save(a.output/'annotated.png')
 payload=dict(image=str(a.image.resolve()),classifier=str(a.classifier.resolve()),classifier_sha256=hashlib.sha256(a.classifier.read_bytes()).hexdigest(),classifier_device=str(next(classifier.parameters()).device),segmenter_device=str(next(yolo.predictor.model.model.parameters()).device),classes=labels,head_outputs=75,strict_load=True,threshold=a.threshold,crop_mode=a.crop_mode,full_image=full,instances=entries,note='Scores are independent uncalibrated sigmoid outputs, not measured accuracy. Multiple labels can be accepted. No hard-coded food candidates or manual relabeling.')
 (a.output/'predictions.json').write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding='utf-8')
 print('FULL IMAGE',full['accepted'],flush=True); print('DEVICES',payload['classifier_device'],payload['segmenter_device'],flush=True)
if __name__=='__main__': main()
