"""Standalone YOLOv8 ONNX camera diagnostic; advisory only, no GPIO."""
import argparse
import ast
import hashlib
import json
import time
from pathlib import Path
from urllib.request import urlopen

URL = "https://huggingface.co/fiacecson20/cctv-ai-fire-smoke/resolve/main/best.onnx"
SHA = "f2699b753e78be8d392bfa63e64bf102ea3ceb8b6086a59dfd8192b61a0c6fad"
WEIGHTS = Path("models/fire_smoke.onnx")


def download(path):
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == SHA:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(URL, timeout=120) as response:
        data = response.read(20_000_000)
    if hashlib.sha256(data).hexdigest() != SHA:
        raise RuntimeError("Model checksum mismatch; refusing to load.")
    path.write_bytes(data)


class VisionModel:
    def __init__(self, path=WEIGHTS, confidence=.35):
        import onnxruntime as ort
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != SHA:
            raise RuntimeError("Unexpected ONNX artifact")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(path), sess_options=opts,
                                            providers=["CPUExecutionProvider"])
        inp = self.session.get_inputs()[0]
        if inp.shape != [1, 3, 320, 320]:
            raise RuntimeError(f"Unexpected input shape: {inp.shape}")
        self.input = inp.name
        metadata = self.session.get_modelmeta().custom_metadata_map
        names = ast.literal_eval(metadata.get("names", "{}"))
        if isinstance(names, list):
            names = dict(enumerate(names))
        self.names = {int(k): str(v).lower() for k, v in names.items()}
        if set(self.names) != {0, 1} or set(self.names.values()) != {"fire", "smoke"}:
            raise RuntimeError(f"Unexpected class metadata: {self.names}")
        self.confidence = confidence
        print("YOLO classes:", self.names, flush=True)

    def predict(self, frame):
        import cv2
        import numpy as np
        started = time.monotonic()
        h, w = frame.shape[:2]
        ratio = min(320 / w, 320 / h)
        nw, nh = round(w * ratio), round(h * ratio)
        left, top = (320 - nw)//2, (320 - nh)//2
        canvas = np.full((320,320,3),114,dtype=np.uint8)
        canvas[top:top+nh,left:left+nw] = cv2.resize(frame,(nw,nh))
        tensor = np.ascontiguousarray(canvas[:,:,::-1].transpose(2,0,1)[None],dtype=np.float32)/255.0
        pred = self.session.run(None,{self.input:tensor})[0]
        if pred.ndim != 3 or pred.shape[0] != 1:
            raise RuntimeError(f"Unexpected output: {pred.shape}")
        pred = pred[0]
        if pred.shape[0] == 6:
            pred = pred.T
        if pred.shape[1] != 6 or not np.isfinite(pred).all():
            raise RuntimeError(f"Expected two-class YOLOv8 output, got {pred.shape}")
        result = {"fire_confidence":0.0,"smoke_confidence":0.0,"detections":[]}
        for cls, name in self.names.items():
            scores = pred[:,4+cls]
            rows = pred[(scores>=self.confidence)&(pred[:,4:].argmax(axis=1)==cls)]
            if not len(rows):
                continue
            boxes = [[float(x-bw/2),float(y-bh/2),float(bw),float(bh)] for x,y,bw,bh in rows[:,:4]]
            conf = [float(v) for v in rows[:,4+cls]]
            indices = cv2.dnn.NMSBoxes(boxes,conf,self.confidence,.45)
            for i in np.asarray(indices,dtype=int).reshape(-1):
                x,y,bw,bh=boxes[i]
                coords=[round(max(0,min(w-1,(x-left)/ratio))),round(max(0,min(h-1,(y-top)/ratio))),
                        round(max(0,min(w-1,(x+bw-left)/ratio))),round(max(0,min(h-1,(y+bh-top)/ratio)))]
                result["detections"].append({"class":name,"confidence":round(conf[i],4),"xyxy":coords})
                result[name+"_confidence"]=max(result[name+"_confidence"],round(conf[i],4))
        result["inference_ms"]=round((time.monotonic()-started)*1000,1)
        return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--download",action="store_true")
    p.add_argument("--source",default="0")
    p.add_argument("--duration",type=float,default=60)
    p.add_argument("--show",action="store_true")
    p.add_argument("--confidence",type=float,default=.35)
    a=p.parse_args()
    if not 0<a.confidence<1 or not 0<a.duration<=3600:
        p.error("Invalid confidence or duration")
    if a.download:
        download(WEIGHTS)
        print("Verified model downloaded:",WEIGHTS)
        return
    import cv2
    model=VisionModel(confidence=a.confidence)
    source=int(a.source) if a.source.isdecimal() else a.source
    cap=cv2.VideoCapture(source)
    if isinstance(source,int):
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
        cap.set(cv2.CAP_PROP_BUFFERSIZE,1)
    if not cap.isOpened():
        cap.release()
        raise RuntimeError("Camera/video unavailable")
    start=time.monotonic()
    count=0
    try:
        while time.monotonic()-start<a.duration:
            ok,frame=cap.read()
            if not ok:
                if isinstance(source,int):
                    raise RuntimeError("Camera read failed")
                break
            r=model.predict(frame)
            count+=1
            print(json.dumps({"frame":count,"fps":round(count/max(.001,time.monotonic()-start),2),**r}),flush=True)
            if a.show:
                for d in r["detections"]:
                    x,y,x2,y2=d["xyxy"]
                    cv2.rectangle(frame,(x,y),(x2,y2),(0,0,255),2)
                    cv2.putText(frame,f"{d['class']} {d['confidence']:.2f}",(x,max(15,y-5)),cv2.FONT_HERSHEY_SIMPLEX,.5,(0,0,255),1)
                cv2.imshow("SmartFire Vision - Q to quit",frame)
                if cv2.waitKey(1)&255==ord("q"):
                    break
    finally:
        cap.release()
        if a.show:
            cv2.destroyAllWindows()


if __name__=="__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped.")
