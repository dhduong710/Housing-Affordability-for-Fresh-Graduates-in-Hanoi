"""Member 6 inference contract. Load trusted local artifact only."""
import argparse
from .core import *


def load_bundle(path=MODELS/'best_model.joblib'):
    path=Path(path); meta=read_json(path.with_name('model_metadata.json'))
    require(sha(path)==meta['model_sha256'],'Model artifact hash mismatch')
    require(all(meta['environment'][k]==environment()[k] for k in ('numpy','pandas','scipy','sklearn','joblib')),'Incompatible library version; install requirements-ml.txt')
    return joblib.load(path),meta


def predict_price(bundle,meta,*,area_m2,district_normalized,ward_normalized,bedrooms=None,bathrooms=None):
    a=float(area_m2); require(np.isfinite(a) and a>0,'area_m2 must be positive and finite')
    district=str(district_normalized).strip(); ward=str(ward_normalized).strip()
    require(bool(district) and bool(ward),'Location required')
    require(district in meta['locations'] and ward in meta['locations'][district], 'Unknown district/ward pair; use manual price instead')
    warnings=[]; pair=meta['locations'][district][ward]
    if pair['n']<meta['low_support_threshold']: warnings.append('Low development support for district/ward; manual price recommended.')
    lo,hi=meta['area_range_m2']; require(lo<=a<=hi,'Area outside development range; use manual price instead')
    if not pair['area_min']<=a<=pair['area_max']: warnings.append('Area outside observed range for this location.')
    row={'area_m2':a,'district_normalized':district,'ward_normalized':ward}
    for col,value in [('bedrooms',bedrooms),('bathrooms',bathrooms)]:
        if value is None: row[col]=np.nan; warnings.append(f'{col} missing; training-fitted imputation used if required by model.')
        else:
            v=float(value); require(np.isfinite(v) and v>=0 and v.is_integer(),f'Invalid {col}')
            limits=meta['room_ranges'][col]
            require(limits[0]<=v<=limits[1],f'{col} outside development range; use manual price instead')
            row[col]=v
    p=float(bundle.predict(pd.DataFrame([row],columns=FEATURES))[0]); require(np.isfinite(p) and p>0,'Invalid prediction')
    return {'price_vnd':p,'model_family':meta['winner']['family'],'dataset_version':meta['dataset_version'],'test_mae_vnd':meta['test_metrics']['mae_vnd'],'warnings':warnings,'scope':'Advertised price at November 2026 snapshot; MAE is aggregate, not an individual prediction interval.'}


def main():
    p=argparse.ArgumentParser(); p.add_argument('--area',type=float,required=True); p.add_argument('--district',required=True); p.add_argument('--ward',required=True); p.add_argument('--bedrooms',type=float); p.add_argument('--bathrooms',type=float); a=p.parse_args()
    model,meta=load_bundle(); print(json.dumps(predict_price(model,meta,area_m2=a.area,district_normalized=a.district,ward_normalized=a.ward,bedrooms=a.bedrooms,bathrooms=a.bathrooms),ensure_ascii=False,indent=2))

if __name__=='__main__': main()
