"""Experimental four-sensor classifier, trained on synthetic episodes only."""
import argparse
import csv
import json
import math
from collections import deque
from pathlib import Path
from zipfile import ZipFile

BASE = ['temperature_c', 'humidity_pct', 'mq2_voltage_v', 'flame_detected']
WINDOW = 5
AI_FIELDS = ['sensor_ai_state', 'sensor_ai_candidate', 'sensor_ai_score',
             'sensor_ai_window_ready', 'sensor_ai_samples', 'sensor_ai_out_of_range',
             'sensor_ai_reason', 'sensor_ai_input_validated', 'sensor_ai_proxy']


def features(frame, columns=BASE):
    out = frame[columns].astype(float).copy()
    for c in columns[:-1]:
        s = out[c]
        out[c+'_mean'] = s.rolling(WINDOW, min_periods=1).mean()
        out[c+'_std'] = s.rolling(WINDOW, min_periods=2).std().fillna(0)
        out[c+'_diff'] = s - s.shift(WINDOW-1).fillna(s.iloc[0])
    return out


def train(source, target, include_sharp=False):
    columns = BASE[:-1] + ['dust_voltage_v', BASE[-1]] if include_sharp else BASE
    import joblib
    import numpy as np
    import pandas as pd
    import sklearn
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import confusion_matrix, roc_auc_score
    with ZipFile(source) as z:
        with z.open('smartfire_ai_v1/datasets/fire_detection_synthetic_dataset.csv') as f:
            d = pd.read_csv(f)
    d = d.sort_values(['episode_id','timestamp'])
    d = d[d.groupby('episode_id').cumcount()%2 == 0].reset_index(drop=True)
    ep = d[['episode_id','scenario']].drop_duplicates()
    tr, other = train_test_split(ep,test_size=.4,random_state=42,stratify=ep.scenario)
    va, te = train_test_split(other,test_size=.5,random_state=42,stratify=other.scenario)
    def build(e, variants):
        xx, yy = [], []
        for _, g in d[d.episode_id.isin(e.episode_id)].groupby('episode_id'):
            for dt, scale in variants:
                s = g.copy()
                s['temperature_c'] += dt
                s['mq2_voltage_v'] *= scale
                xx.append(features(s, columns).iloc[WINDOW-1:])
                yy.extend(s.label_fire_alarm.iloc[WINDOW-1:])
        return pd.concat(xx,ignore_index=True), np.asarray(yy)
    # Episode split precedes synthetic augmentation. No live records or test labels fitted.
    variants = [(dt,scale) for dt in (-10,0,5) for scale in (.7,1,1.6)]
    X,y=build(tr,variants)
    model=HistGradientBoostingClassifier(random_state=42,max_iter=100).fit(X,y)
    V,vy=build(va,variants)
    def metrics(y,score,threshold):
        tn,fp,fn,tp=map(int,confusion_matrix(y,score>=threshold,labels=[0,1]).ravel())
        return dict(threshold=float(threshold),accuracy=(tn+tp)/len(y),recall=tp/(tp+fn),precision=tp/max(1,tp+fp),fpr=fp/(fp+tn),tn=tn,fp=fp,fn=fn,tp=tp,auc=float(roc_auc_score(y,score)))
    vs=model.predict_proba(V)[:,1]
    candidates=[metrics(vy,vs,t) for t in np.arange(.05,.96,.025)]
    feasible=[m for m in candidates if m['fpr']<=.05]
    chosen=max(feasible,key=lambda m:(m['recall'],-m['fpr'])) if feasible else min(candidates,key=lambda m:(m['fpr'],-m['recall']))
    fire=round(chosen['threshold'],6); warning=fire/2
    T,ty=build(te,[(0,1)])
    U,uy=build(te,[(-8,.8),(-4,1.4),(3,1.3)])
    report=dict(window_samples=WINDOW,dataset='synthetic only',train_episodes=len(tr),validation_episodes=len(va),test_episodes=len(te),validation=chosen,test_original=metrics(ty,model.predict_proba(T)[:,1],fire),test_shifted=metrics(uy,model.predict_proba(U)[:,1],fire),warning_threshold=warning,features=list(X.columns))
    bundle=dict(window_samples=WINDOW,model=model,features=list(X.columns),ranges={c:[float(X[c].min()),float(X[c].max())] for c in columns},fire=fire,warning=warning,sklearn_version=sklearn.__version__)
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    joblib.dump(bundle,target,compress=3)
    target.with_suffix('.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


class SensorAI:
    def __init__(self, model_path):
        import joblib, sklearn
        self.bundle=joblib.load(model_path)
        if self.bundle['sklearn_version'] != sklearn.__version__:
            raise RuntimeError('scikit-learn version mismatch; train locally')
        if self.bundle.get('window_samples', 10) != WINDOW:
            raise RuntimeError('Model window mismatch; retrain both adaptive models with --train')
        self.reset()

    def reset(self):
        self.buffer=deque(maxlen=WINDOW);self.last=None

    def predict(self,row):
        import pandas as pd
        r=dict(sensor_ai_state='FAULT',sensor_ai_candidate='',sensor_ai_score=None,
               sensor_ai_window_ready=False,sensor_ai_samples=0,sensor_ai_out_of_range='',
               sensor_ai_reason='Synthetic model; advisory only',sensor_ai_input_validated=False,
               sensor_ai_proxy='none_v2_sharp_excluded')
        try:
            vals=[float(row[k]) for k in ('temperature_c','humidity_pct','mq2_estimated_ao_v','flame_detected')]
            t,h,m,f=vals;stamp=float(row['elapsed_s'])
            if not all(map(math.isfinite,vals+[stamp])) or not (-40<=t<=80 and 0<=h<=100 and 0<=m<=5.5 and f in (0,1)):
                raise ValueError('Invalid sensor reading')
            sample=dict(zip(BASE,vals))
            if 'dust_voltage_v' in self.bundle['ranges']:
                sample['dust_voltage_v'] = float(row['sharp_estimated_ao_peak_v'])
                if not math.isfinite(sample['dust_voltage_v']):
                    raise ValueError('Invalid Sharp reading')
            ood=[k for k,v in sample.items() if not self.bundle['ranges'][k][0]<=v<=self.bundle['ranges'][k][1]]
            if ood:
                self.reset();r['sensor_ai_out_of_range']=','.join(ood);r['sensor_ai_reason']='Outside synthetic training domain';return r
            if self.last is not None and not 1.5<=stamp-self.last<=2.8:
                self.reset()
            self.last=stamp;self.buffer.append(sample)
            r['sensor_ai_samples']=len(self.buffer)
            if len(self.buffer)<WINDOW:
                r['sensor_ai_state']='WARMUP';return r
            columns = list(self.bundle['ranges'])
            X=features(pd.DataFrame(self.buffer),columns).iloc[[-1]][self.bundle['features']]
            s=float(self.bundle['model'].predict_proba(X)[0,1])
            state='FIRE' if s>=self.bundle['fire'] else 'WARNING' if s>=self.bundle['warning'] else 'NORMAL'
            r.update(sensor_ai_state=state,sensor_ai_candidate=state,sensor_ai_score=round(s,6),sensor_ai_window_ready=True)
        except Exception as exc:
            self.reset();r['sensor_ai_reason']=str(exc)
        return r


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--train',type=Path)
    p.add_argument('--model',type=Path,default=Path('ai/fire_model_v2.joblib'))
    p.add_argument('--replay',type=Path)
    p.add_argument('--include-sharp',action='store_true')
    a=p.parse_args()
    if a.train:
        train(a.train,a.model,a.include_sharp)
    elif a.replay:
        ai=SensorAI(a.model)
        with a.replay.open(newline='') as f:
            for row in csv.DictReader(f):
                print(json.dumps(ai.predict(row)))
    else:
        p.error('Specify --train ZIP or --replay CSV')

if __name__=='__main__':
    main()
