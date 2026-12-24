"""M5-v2: native LightGBM inference. All monetary outputs in VND."""
import hashlib, json, argparse
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb
ROOT=Path(__file__).resolve().parents[2]
F=['area_m2','district_normalized','ward_normalized','bedrooms','bathrooms']
CATS=['district_normalized','location_key']

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,msg):
    if not ok: raise ValueError(msg)
def features(frame,levels):
    x=frame[F].copy()
    x['location_key']=x.district_normalized+' | '+x.ward_normalized
    x=x.drop(columns='ward_normalized')
    for c in CATS: x[c]=pd.Categorical(x[c],categories=levels[c])
    return x

def batch_price(model,meta,frame):
    p=np.exp(model.predict(features(frame,meta['category_levels']),num_threads=2))*frame.area_m2.to_numpy()*1e6
    require(np.isfinite(p).all() and (p>0).all(),'Invalid prediction')
    return p

def load_bundle(directory=ROOT/'models/v2'):
    directory=Path(directory); meta=json.loads((directory/'model_metadata.json').read_text())
    path=directory/'lightgbm_model.txt'
    require(meta['model_sha256']==sha(path),'Model hash mismatch')
    require(meta['lightgbm_version']==lgb.__version__,'Install pinned LightGBM version')
    return lgb.Booster(model_file=str(path)),meta

def predict_price(model,meta,*,area_m2,district_normalized,ward_normalized,bedrooms=None,bathrooms=None):
    a=float(area_m2); lo,hi=meta['area_range_m2']; require(np.isfinite(a) and lo<=a<=hi,'Area outside development range; use manual price')
    d=str(district_normalized).strip(); w=str(ward_normalized).strip()
    require(d in meta['locations'] and w in meta['locations'][d],'Unknown district/ward pair; use manual price')
    loc=meta['locations'][d][w]; warnings=[]
    if loc['n']<30: warnings.append('Low location support; manual price recommended.')
    if not loc['area_min']<=a<=loc['area_max']: warnings.append('Area outside observed location range.')
    row=dict(area_m2=a,district_normalized=d,ward_normalized=w)
    for c,v in [('bedrooms',bedrooms),('bathrooms',bathrooms)]:
        if v is None: row[c]=np.nan; warnings.append(c+' missing; native missing-value handling.')
        else:
            v=float(v); lo,hi=meta['room_ranges'][c]; require(np.isfinite(v) and v.is_integer() and lo<=v<=hi,'Invalid or unsupported '+c+'; use manual price');row[c]=v
    p=float(batch_price(model,meta,pd.DataFrame([row]))[0])
    band='lt3' if p<3e9 else '3to5' if p<5e9 else '5to10' if p<10e9 else 'ge10'
    r=meta['sensitivity_ratios'][band]
    return dict(price_vnd=p,model_family='lightgbm',model_version='M5-v2',dataset_version=meta['dataset_version'],cv_mae_vnd=meta['cv_metrics']['mae_vnd'],retrospective_test_mae_vnd=meta['retrospective_test_metrics']['mae_vnd'],warnings=warnings,sensitivity_low_vnd=p*r['q10'],sensitivity_high_vnd=p*r['q90'],sensitivity_note='Development OOF error-ratio scenarios, not calibrated prediction intervals.',scope='November 2026 advertised prices; reused holdout is retrospective, not independent validation.')

def main():
    p=argparse.ArgumentParser();p.add_argument('--area',type=float,required=True);p.add_argument('--district',required=True);p.add_argument('--ward',required=True);p.add_argument('--bedrooms',type=float);p.add_argument('--bathrooms',type=float);a=p.parse_args()
    m,meta=load_bundle();print(json.dumps(predict_price(m,meta,area_m2=a.area,district_normalized=a.district,ward_normalized=a.ward,bedrooms=a.bedrooms,bathrooms=a.bathrooms),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
