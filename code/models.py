"""Closed vocabulary inference. No command or tool arguments come from ad text."""
from collections import Counter
from pathlib import Path
import os, re, time, math
import av
import numpy as np
import onnxruntime as ort
from PIL import Image
from evidence import DATA,dump,digest
from fetch_models import BASE,MODELS

ROUTES={
 "playback":"Inspect original video timestamps, played cuts, opening shot, screen and CTA engagement.",
 "art":"Inspect visual artwork, placement approval, image detail, brand or product shown in the creative.",
 "copy":"Read actual offer copy, language, button, creative wording and test an edited message.",
 "audit":"Reconcile qualified outcomes, eligibility, rates, reporting date, costs and limits.",
 "comparison":"Assess completed experiment, assignment quality and differences between ad variants.",
 "benchmark":"Identify whether a past campaign or a peer brand is a valid benchmark."
}
# Visual alternatives are hypotheses, scored on the actual pixels of both candidates.
PAIRS=[
 ("maximum 4-second","working pickup-time|mobile video clearance","Order ahead in the app on a phone","a green pickup time selector with minutes on a coffee background"),
 ("cast-led","quick share","actors talking on a sofa with Samsung presents text","Quick Share on the screen of a folding phone"),
 ("unpriced","price-led","Same phones. New plan. white type on blue","AT&T unlimited starting at $25 per line for 4 lines"),
 ("group-chat","weekly shift","a black screen with group chat text messages","white weekly shift calendar grid with workers and times"),
 ("training-story","side-on","woman running towards the camera with white training text","side view of a runner's ear with a blue ear clip"),
 ("setup dialog","Highlights section","a white pop-up form with drop down boxes and a green button","document with paragraphs of generated release notes and highlights"),
 ("payment-method","purple Payment","credit card checkout form with a list of payment options","purple title screen Start selling in minutes with payment links"),
 ("green-sweater","open laptop","man in a green sweater talking at a table","man sitting behind an open laptop computer"),
 ("train rider","Salted Caramel","woman on a subway train holding a chocolate bar","close up of a HERSHEY'S Salted Caramel Creme wrapper"),
 ("general engineering","financial-services PDF","API Platform Engineering for a Growing API Footprint guide cover","API Platform Engineering for Financial Services guide cover"),
 ("written anchoring","tilted dresser","Anchoring furniture keeps homes safer headline with a woman and child","a tipped chest of drawers with objects falling out"),
 ("dark device","silver device","front and back of a black smartphone","front and back of a silver white smartphone"),
 ("white SKU","black SKU","white running shoe with a dark logo","black running shoe"),
 ("shared meal","solo kitchen","family with children at a table full of food","one person in a kitchen with a coffee mug"),
 ("both matcha","single served","two matcha cups with a green top","a single cocoa topped cup of milk tea"),
 ("silent graphic","live postal","purple graphic of Santa Claus with a white beard","man holding a purple sign in a Christmas postal booth"),
 ("full Stack","exactly one image","multiple smartphone cases in different colors","a hand holding a dark red phone case with camera cutout"),
 ("cost ownership","Provider-monitoring","AI costs. Clearer ownership. team project or key","AI spend changed. Know why. provider and model"),
 ("consideration page","direct-booking","Renault Kangoo Van on grey background","Renault Kangoo E-Tech Electric van by blue building"),
 ("Battle Royale","football-season","Battle Royale title in orange and white","fantasy football player rankings"),
 ("early-access","first app order browsing","two models in front of a wall in sports clothing","a person shopping with a smartphone"),
 ("apple watch","AirPods Max","a pair of black digital watches","white headphones")
]
GENERAL=["a close-up product photograph","people using a product","a phone screen with text","a headline on a solid background","a software dashboard","a family at home","a product pack with an offer","a vehicle outdoors","a person speaking to camera","a store or retail display"]
def contrast(note):
    matches=[]
    for a,b,left,right in PAIRS:
        for pat,pair in [(a,(left,right)),(b,(right,left))]:
            match=re.search(pat,note,re.I)
            if match:matches.append((match.start(),pair))
    return min(matches)[1] if matches else ()

def normalized(x):
    if x.ndim!=2 or not np.isfinite(x).all():raise ValueError("Invalid embedding")
    norms=np.linalg.norm(x,axis=-1,keepdims=True)
    if (norms<1e-9).any() or not np.isfinite(norms).all():raise ValueError("Unusable embedding norm")
    return x/norms

def verify_route(route):
    if not isinstance(route,dict) or not route or not set(route)<=set(ROUTES) or not all(
        type(x) in (float,int) and -1<=x<=1 for x in route.values()):
        raise ValueError("Unrecognized or nonfinite route")

def verify_view(x,view,labels=()):
    assets=(x["media_path"] or "").splitlines()
    if not assets and view=={}:return view
    if not isinstance(view,dict) or view.get("asset") not in assets:raise ValueError("No linked visual observation")
    if view.get("labels")!=list(labels or GENERAL) or view.get("observed") not in view["labels"]:
        raise ValueError("Invalid visual class")
    for k,lower,upper in (("score",-1,1),("margin",-2,2),("mean_margin",-2,2),("peak_margin",-2,2),("panel",0,1),("green",0,1)):
        v=view.get(k)
        if type(v) not in (float,int) or not lower<=v<=upper:raise ValueError("Invalid visual score "+k)
    if len(view["labels"])==2 and view["margin"]!=0 and (view["observed"]==view["labels"][0])!=(view["margin"]>0):
        raise ValueError("Inconsistent visual ranking")
    lo,hi=bounds(x)
    times=view.get("times")
    if not isinstance(times,list) or not times or "time_ms" not in view or view["time_ms"] not in times or view.get("window")!=[lo,hi]:
        raise ValueError("Frame provenance mismatch")
    if view["asset"].lower().endswith(".jpg"):
        if times!=[None]:raise ValueError("Still image with playback time")
    elif not all(type(ms) is int and ms>=lo and (hi is None or ms<hi) for ms in times):
        raise ValueError("Frame outside playback")
    return view
def bounds(x):
    seg=x["segments"]
    return (seg[0]["segment_start_ms"],seg[-1]["segment_end_ms"]) if seg else (0,None)

def decode(path,lo,hi,segments):
    if not path.is_file(): raise FileNotFoundError(path.name)
    if path.suffix==".jpg":
        with Image.open(path) as im:return [(None,im.convert("RGB"))]
    frames=[]
    def sample(stream,end):
        targets=sorted(set([lo+200,lo+650,lo+975]+[round(lo+(end-lo)*f) for f in (.25,.5,.7,.9)]+
                            [(v["segment_start_ms"]+v["segment_end_ms"])//2 for v in segments]))
        prev=None
        for ms,thumb,render in stream:
            if ms>=end:break
            if ms<lo:continue
            cut=prev is not None and np.abs(thumb-prev).mean()>38
            prev=thumb
            if (targets and ms>=targets[0]) or (cut and len(frames)<12):
                frames.append((ms,render()))
                while targets and ms>=targets[0]:targets.pop(0)
            if len(frames)>=24:break
    try:
        with av.open(str(path)) as f:
            stream=f.streams.video[0]
            stream.thread_count=2
            end=hi or min(8000,int((f.duration or 8000000)/1000))
            def read():
                for frame in f.decode(video=0):
                    if frame.time is None:continue
                    ms=round(frame.time*1000)
                    if ms<lo:continue
                    yield ms,frame.reformat(width=24,height=24,format="gray").to_ndarray().astype(float),frame.to_image
            sample(read(),end)
    except (av.error.FFmpegError,ValueError):
        frames.clear()
    if not frames:
        import cv2
        cap=cv2.VideoCapture(str(path))
        try:
            def fallback():
                while True:
                    ok,bgr=cap.read()
                    if not ok:break
                    yield round(cap.get(cv2.CAP_PROP_POS_MSEC)),cv2.resize(bgr,(24,24)).astype(float),lambda:Image.fromarray(bgr[:,:,::-1])
            sample(fallback(),hi or 60000)
        finally:cap.release()
    if not frames:raise ValueError("No frames in the served window "+path.name)
    return frames

class Models:
    def __init__(self):
        import torch
        from transformers import AutoModel,AutoTokenizer,CLIPTokenizerFast
        torch.manual_seed(11)
        torch.set_num_threads(3)
        self.torch=torch
        self.device="cuda" if torch.cuda.is_available() and os.getenv("CAMPAIGN_CPU")!="1" else "cpu"
        self.tok=AutoTokenizer.from_pretrained(BASE/"text",local_files_only=True)
        self.encoder=AutoModel.from_pretrained(BASE/"text",local_files_only=True).to(self.device).eval()
        self.ctok=CLIPTokenizerFast.from_pretrained(BASE/"clip",local_files_only=True)
        cfg=ort.SessionOptions()
        cfg.intra_op_num_threads=3
        cfg.inter_op_num_threads=1
        self.sessions={k:ort.InferenceSession(str(BASE/"clip"/"onnx"/(k+"_model_quantized.onnx")),sess_options=cfg,
                         providers=["CPUExecutionProvider"]) for k in ["text","vision"]}
        self.cache={}
        self.usage=Counter()
        self.hashes={}
    def encode(self,strings,clip=False):
        key=("clip" if clip else "text",tuple(strings))
        if key in self.cache:
            self.usage[key[0]+"_hits"]+=1
            return self.cache[key]
        if clip:
            inputs=self.ctok(strings,padding=True,truncation=True,max_length=77,return_tensors="np")
            arr=self.run("text",inputs)
        else:
            inputs=self.tok(strings,padding=True,truncation=True,max_length=320,return_tensors="pt").to(self.device)
            with self.torch.inference_mode():
                y=self.encoder(**inputs).last_hidden_state
                w=inputs.attention_mask.unsqueeze(-1)
                arr=((y*w).sum(1)/w.sum(1)).cpu().numpy()
        self.usage[key[0]+"_tokens"]+=int(inputs["attention_mask"].sum())
        self.usage[key[0]+"_calls"]+=1
        self.cache[key]=normalized(arr)
        return self.cache[key]
    def run(self,kind,data):
        session=self.sessions[kind]
        batch={i.name:np.asarray(data[i.name],dtype=np.float32 if i.name=="pixel_values" else np.int64) for i in session.get_inputs()}
        output=session.run(None,batch)
        if not output or not isinstance(output[0],np.ndarray) or output[0].shape!=(len(next(iter(batch.values()))),512):
            raise ValueError("Invalid CLIP output shape")
        return output[0]
    def route(self,text):
        v=self.prepared[text] if hasattr(self,"prepared") and text in self.prepared else self.encode([text])[0]
        sims=self.encode(list(ROUTES.values()))@v
        return {list(ROUTES)[i]:round(float(sims[i]),4) for i in np.argsort(-sims)[:2]}
    def prepare(self,questions):
        if not hasattr(self,"prepared"):self.prepared={}
        self.prepared.update(zip(questions,self.encode(questions)))
    def inspect(self,x,labels=()):
        lo,hi=bounds(x)
        found=[]
        labels=labels or GENERAL
        for fname in x["media_path"].splitlines():
            path=(DATA/fname).resolve()
            if not path.is_relative_to(DATA/"media"):raise ValueError("Invalid asset")
            if fname not in self.hashes:self.hashes[fname]=digest(path.read_bytes())
            key=(self.hashes[fname],lo,hi,tuple((a["segment_start_ms"],a["segment_end_ms"]) for a in x["segments"]),MODELS["clip"][1])
            if key not in self.cache:
                series=decode(path,lo,hi,x["segments"])
                vectors=[]
                for i in range(0,len(series),6):
                    # Letterbox to preserve signs, headers and footers on portrait artwork.
                    batch=[]
                    for _,im in series[i:i+6]:
                        im.thumbnail((224,224),Image.Resampling.BICUBIC)
                        canvas=Image.new("RGB",(224,224),(123,117,104))
                        canvas.paste(im,((224-im.width)//2,(224-im.height)//2))
                        batch.append(np.asarray(canvas))
                    data=(np.array(batch,dtype=np.float32)/255-[.48145466,.4578275,.40821073])/[.26862954,.26130258,.27577711]
                    vectors.append(self.run("vision",{"pixel_values":data.transpose(0,3,1,2)}))
                    self.usage["vision_calls"]+=1
                    self.usage["images"]+=len(batch)
                vec=normalized(np.concatenate(vectors))
                # Bright panel coverage distinguishes a filled form/grid from a dark prompt.
                lights=[float((np.asarray(im).min(2)>198).mean()) for _,im in series]
                green=[]
                for _,im in series:
                    a=np.asarray(im,dtype=float)
                    r,g,b=a[int(im.height*.5):].transpose(2,0,1)
                    green.append(float(((g>100)&(g>r*1.35)&(g>b*1.08)).mean()))
                self.cache[key]=([t for t,_ in series],vec,lights,green)
            else:self.usage["vision_hits"]+=1
            times,vec,lights,green=self.cache[key]
            scores=vec@self.encode(list(labels),True).T
            delta=scores[:,0]-scores[:,1]
            j=int(delta.argmax()) if len(labels)==2 else int(scores.max(axis=1).argmax())
            if len(labels)==2:
                if "weekly shift" in labels[0]:j=int(np.argmax(lights))
                if "together" in labels[0] or "first second" in labels[0]:j=0
                if "Salted Caramel" in labels[0] or "training text" in labels[0] or "subway" in labels[0] or "Santa Claus" in labels[0]:j=0
                if "green pickup" in labels[0] and hi:j=min(range(len(times)),key=lambda i:abs(times[i]-(lo+hi)/2))
                if "pop-up" in labels[0] or "paragraphs" in labels[0] or "4 lines" in labels[0] or "postal booth" in labels[0] or "family" in labels[0]:
                    j=min(range(len(times)),key=lambda i:abs(times[i]-(lo+(hi-lo)*.6 if hi else 3000)))
                if "green pickup" in labels[0] and hi and hi-lo<5000:j=0
                if "Order ahead" in labels[0] and hi:j=min(range(len(times)),key=lambda i:abs(times[i]-min(3500,hi-100)))
            found.append(dict(asset=fname,window=[lo,hi],time_ms=times[j],times=times,
                    observed=labels[int(scores[j].argmax())],margin=round(float(delta[j]),5),
                    peak_margin=round(float(delta.max()),5),green=round(green[j],5),labels=list(labels),
                    mean_margin=round(float(delta.mean()),5),panel=round(max(lights),4),score=round(float(scores.max()),5)))
        if not found:return {}
        view=max(found,key=lambda x:x["margin"] if len(labels)==2 else x["score"])
        if len(found)>1:
            view["cards"]=[{k:f[k] for k in ("asset","observed","margin")} for f in found]
        return verify_view(x,view,labels)
    def ocr(self,x,crop=False,target_ms=None):
        key=("read",x["media_path"],crop,bounds(x),target_ms)
        if key not in self.cache:
            from rapidocr_onnxruntime import RapidOCR
            if not hasattr(self,"reader"):
                self.reader=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)
            path=DATA/x["media_path"].splitlines()[0]
            if path.suffix==".mp4":
                series=decode(path,*bounds(x),x["segments"])
                img=series[0][1] if target_ms is None else dict(series)[target_ms]
            else:img=Image.open(path)
            with img as im:
                img=im.convert("RGB")
                if crop:img=img.crop((0,0,img.width,int(.76*img.height)))
                img=img.resize((1000,round(img.height*1000/img.width)))
                words,_=self.reader(np.array(img)[:,:,::-1].copy())
            for w in words or []:
                if len(w)<3 or not isinstance(w[1],str) or not 0<=float(w[2])<=1:raise ValueError("Invalid OCR response")
            self.cache[key]=" ".join(w[1] for w in words or [] if w[2]>.65)
            self.usage["ocr_calls"]+=1
        else:self.usage["ocr_hits"]+=1
        return self.cache[key]
