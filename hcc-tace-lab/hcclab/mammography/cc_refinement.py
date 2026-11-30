"""Experimental CC refinement under the frozen Digital Eye per-image budget."""
from functools import lru_cache
from hashlib import file_digest
import json

import cv2
import numpy as np

from . import analysis,digital_eye
from .pixels import fingerprint
from .quality_tree import predict
from .references import iou,projected_size

METHOD="digital-eye-cc-refinement-v1"
FOREST_SHA256="eaeb7576541d616fe8596384a3e302f5922f65c980e6b648654bad26067d47cd"
SOURCE_ONNX_SHA256="3f83428f347f84e224aef26b64a1e1fc54e28a414635a3728f3932dc337bbdc3"
BRANCHES=("full","mirror","breast","upper","lower")
POOL_LIMIT=20
ANCHOR=.5


@lru_cache(maxsize=2)
def verified(forest_path,manifest_path,forest_version,manifest_version):
    with forest_path.open("rb") as stream:
        checksum=file_digest(stream,"sha256").hexdigest()
    config=json.loads(manifest_path.read_text())
    expected={"method":METHOD,"forest_sha256":FOREST_SHA256,"source_onnx_sha256":SOURCE_ONNX_SHA256,
              "source_threshold":digital_eye.THRESHOLD,"pool_limit":POOL_LIMIT,"anchor":ANCHOR,
              "count_policy":"baseline_per_image","mlo_policy":"original"}
    if checksum!=FOREST_SHA256 or any(config.get(k)!=v for k,v in expected.items()):
        raise ValueError("CC refinement provenance or operating policy changed.")
    forest=json.loads(forest_path.read_text())
    if forest["features"]!=33 or forest["link"]!="logistic":
        raise ValueError("Unexpected CC quality forest geometry.")
    return config,forest


def detector(root):
    source=digital_eye.detector(root)
    folder=root/"models"
    forest=folder/(METHOD+".forest.json")
    manifest=folder/(METHOD+".json")
    if source is None or source[1]["onnx_sha256"]!=SOURCE_ONNX_SHA256 or not forest.is_file() or not manifest.is_file():
        return None
    try:
        config,weights=verified(forest,manifest,fingerprint(forest),fingerprint(manifest))
        return source,config,weights
    except (ValueError,OSError,KeyError,TypeError):
        return None


def crop_locations(pixels):
    work=analysis.prepare(pixels)
    h,w=pixels.shape
    sh,sw=work.pixels.shape
    l,t,r,b=work.bounds
    left,top=max(0,int(l*w/sw)-int(.02*w)),max(0,int(t*h/sh)-int(.02*h))
    right,bottom=min(w,int(np.ceil(r*w/sw))+int(.02*w)),min(h,int(np.ceil(b*h/sh))+int(.02*h))
    length=int(np.ceil((bottom-top)*2/3))
    return work,[(left,top,right,bottom),(left,top,right,top+length),(left,bottom-length,right,bottom)]


def map_candidate(p,tile,width,height):
    left,top,right,bottom=tile
    x1,y1,x2,y2=p["box"]
    if ((left>0 and x1<.03) or (right<width and x2> .97)
            or (top>0 and y1<.03) or (bottom<height and y2> .97)):
        return None
    return {"box":[(left+x1*(right-left))/width,(top+y1*(bottom-top))/height,
                   (left+x2*(right-left))/width,(top+y2*(bottom-top))/height],"score":p["score"]}


def local_features(pixels,boxes):
    output=[]
    h,w=pixels.shape
    for x1,y1,x2,y2 in boxes:
        cx,cy=(x1+x2)/2,(y1+y2)/2
        bw,bh=x2-x1,y2-y1
        l,r=max(0,int((cx-bw)*w)),min(w,int(np.ceil((cx+bw)*w)))
        t,b=max(0,int((cy-bh)*h)),min(h,int(np.ceil((cy+bh)*h)))
        crop=pixels[t:max(t+1,b),l:max(l+1,r)]
        patch=cv2.resize(crop,(64,64),interpolation=cv2.INTER_AREA).astype(np.float64)/255
        a,c=np.clip(np.rint((np.array([x1,x2])*w-l)/max(r-l,1)*64).astype(int),0,64)
        d,e=np.clip(np.rint((np.array([y1,y2])*h-t)/max(b-t,1)*64).astype(int),0,64)
        a,d=min(a,63),min(d,63)
        mask=np.zeros((64,64),dtype=bool)
        mask[d:max(d+1,e),a:max(a+1,c)]=True
        inside,outside=patch[mask],patch[~mask]
        output.append([float(inside.mean()-outside.mean()) if outside.size else 0.,float(inside.std()),
                       float(outside.std()) if outside.size else 0.,float(np.abs(np.diff(patch,axis=0)).mean()),
                       float(np.abs(np.diff(patch,axis=1)).mean()),float((patch==0).mean())])
    return output


def feature_matrix(pixels,work,groups):
    marks=[]
    for branch,group in zip(BRANCHES,groups,strict=True):
        marks.extend({**p,"branch":branch,"branch_rank":j+1,"baseline":branch=="full" and j<5} for j,p in enumerate(group))
    matrix=[]
    for p in marks:
        x1,y1,x2,y2=p["box"]
        values=[float(np.log(np.clip(p["score"],1e-7,1-1e-7)/np.clip(1-p["score"],1e-7,1))),np.log(x2-x1),np.log(y2-y1),
                *work.position(p["box"]),p["branch_rank"]/POOL_LIMIT,float(p["baseline"])]
        values.extend(float(p["branch"]==b) for b in BRANCHES)
        for group in groups:
            others=[(iou(p["box"],q["box"]),q["score"]) for q in group]
            values.extend([max((ov for ov,_ in others),default=0.),
                           max((sc for ov,sc in others if ov>=.3),default=0.),
                           max((sc for ov,sc in others if ov>=.5),default=0.)])
        matrix.append(values)
    return marks,np.column_stack((matrix,local_features(pixels,[p["box"] for p in marks])))


def suppress(marks,limit):
    boxes=np.array([p["box"] for p in marks],dtype=np.float64)
    scores=np.array([p["score"] for p in marks],dtype=np.float64)
    areas=(boxes[:,2:]-boxes[:,:2]).prod(axis=1)
    order=np.argsort(-scores,kind="stable")
    selected=[]
    while order.size and len(selected)<limit:
        chosen=int(order[0])
        selected.append(marks[chosen])
        rest=order[1:]
        intersection=np.maximum(0,np.minimum(boxes[chosen,2:],boxes[rest,2:])-
                                np.maximum(boxes[chosen,:2],boxes[rest,:2])).prod(axis=1)
        overlaps=intersection/(areas[chosen]+areas[rest]-intersection)
        order=rest[overlaps<=.5]
    return selected


def infer(runtime,pixels):
    tensor,geometry=digital_eye.letterbox(pixels)
    raw,=runtime.run(None,{"mammogram":tensor})
    return raw,geometry


def proposals(pixels,frame,loaded):
    source,_,forest=loaded
    if frame["view"]=="MLO":
        return [{**p,"source_score":p["score"],"score":2+p["score"],"protected":True,
                 "branch":"full","branch_rank":j+1,"baseline":True}
                for j,p in enumerate(digital_eye.proposals(pixels,frame,source))]
    if frame["view"]!="CC":
        raise ValueError("Unsupported projection for CC refinement.")
    runtime=source[0]
    raw,geometry=infer(runtime,pixels)
    baseline=digital_eye.decode(raw,geometry)
    if not baseline:
        return []
    full=digital_eye.decode(raw,geometry,0.,POOL_LIMIT)
    raw,geometry=infer(runtime,pixels[:,::-1])
    mirror=[{**p,"box":[1-p["box"][2],p["box"][1],1-p["box"][0],p["box"][3]]}
            for p in digital_eye.decode(raw,geometry,0.,POOL_LIMIT)]
    work,locations=crop_locations(pixels)
    h,w=pixels.shape
    crops=[]
    for tile in locations:
        l,t,r,b=tile
        raw,geometry=infer(runtime,pixels[t:b,l:r])
        candidates=digital_eye.decode(raw,geometry,0.,POOL_LIMIT)
        crops.append([mapped for p in candidates if (mapped:=map_candidate(p,tile,w,h)) is not None])
    marks,x=feature_matrix(pixels,work,[full,mirror,*crops])
    q=predict(x,forest)
    ranked=[]
    for p,value in zip(marks,q,strict=True):
        protected=p["baseline"] and p["score"]>=ANCHOR
        ranked.append({**p,"source_score":p["score"],"protected":protected,
                       "score":float(2+p["score"] if protected else value)})
    found=suppress(ranked,len(baseline))
    if len(found)!=len(baseline):
        raise ValueError("CC refinement could not preserve the frozen image budget.")
    return [{**p,"size_mm":projected_size(p["box"],frame)} for p in found]
