# fleece_n.webp (a tileable normal map of short plush pile) and felt.webp (the deck's felt)
import numpy as np, sys
from PIL import Image, ImageFilter
out=sys.argv[1]; rng=np.random.default_rng(7); N=256
def tile_blur(a, r):
    t=np.tile(a,(3,3)); im=Image.fromarray((t*255).clip(0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)); b=np.asarray(im).astype(np.float32)/255; return b[N:2*N,N:2*N]
h=0.55*tile_blur(rng.random((N,N)).astype(np.float32),1.1)+0.3*tile_blur(rng.random((N,N)).astype(np.float32),2.6)+0.15*tile_blur(rng.random((N,N)).astype(np.float32),7)
h=(h-h.min())/(h.max()-h.min())
dx=(np.roll(h,-1,1)-np.roll(h,1,1))*7; dy=(np.roll(h,-1,0)-np.roll(h,1,0))*7
n=np.dstack([-dx,dy,np.ones_like(h)]); n/=np.linalg.norm(n,axis=2,keepdims=True)
Image.fromarray(((n*0.5+0.5)*255).astype(np.uint8)).save(out+'/fleece_n.webp',quality=90)
f=0.6*tile_blur(rng.random((N,N)).astype(np.float32),0.8)+0.4*tile_blur(rng.random((N,N)).astype(np.float32),4)
f=(f-f.min())/(f.max()-f.min()); f=0.30+0.22*f
rgb=np.dstack([f*0.55,f*0.62,f*1.0])
Image.fromarray((rgb*255).clip(0,255).astype(np.uint8)).save(out+'/felt.webp',quality=88)
# back.webp: the printed panel behind the prizes (a soft burst with confetti stars; tinted per machine in the page)
from PIL import ImageDraw
import math
W,H=768,640; yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
cx,cy=W/2,H*1.05; ang=np.arctan2(yy-cy,xx-cx); rad=np.hypot(xx-cx,yy-cy)/H
ray=(np.sin(ang*26)>0).astype(np.float32); ray=np.asarray(Image.fromarray((ray*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32)/255
base=0.62+0.2*ray-0.18*np.clip(rad-0.2,0,1)
img=Image.fromarray((np.dstack([base,base,base])*255).clip(0,255).astype(np.uint8)); d=ImageDraw.Draw(img)
for i in range(70):
    x=rng.random()*W; y=rng.random()*H*0.8; r=4+rng.random()*9; a0=rng.random()*6.28; g=int(205+rng.random()*50)
    pts=[(x+math.cos(a0+k*math.pi/5)*(r if k%2==0 else r*0.42), y+math.sin(a0+k*math.pi/5)*(r if k%2==0 else r*0.42)) for k in range(10)]
    d.polygon(pts, fill=(g,g,g))
img.filter(ImageFilter.GaussianBlur(0.6)).save(out+'/back.webp',quality=86)
