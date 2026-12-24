"""Freeze exploratory CV winner, refit development only, retrospective holdout audit."""
import argparse, platform
from .predict import *
DATA_SHA='68aa055b325e06dbd627aaaa0f92174baec8dcdb070a762110be8f00622833fc'
SPLIT_SHA='846edff256095386c81a8dc7a426274ad5ad95ba5fee47abe7b8a35170feebc7'
WINNER='lgb_unit'
PARAMS=dict(objective='regression',n_estimators=400,learning_rate=.05,num_leaves=31,min_child_samples=20,reg_lambda=1,random_state=4142,verbosity=-1,deterministic=True,force_col_wise=True)
def metrics(y,p):
    e=p-y
    return dict(n=len(y),mae_vnd=float(np.abs(e).mean()),rmse_vnd=float(np.sqrt(np.mean(e**2))),r2=float(1-np.sum(e**2)/np.sum((y-y.mean())**2)),mape_pct=float(np.mean(np.abs(e)/y)*100),bias_vnd=float(e.mean()),median_ae_vnd=float(np.median(np.abs(e))))
def dump(p,v): p.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--jobs',type=int,default=2);args=ap.parse_args()
    data=ROOT/'data/processed/housing_clean.csv';split=ROOT/'results/ml/split_assignments.csv';expl=ROOT/'results/ml_exploration';out=ROOT/'results/ml_v2';models=ROOT/'models/v2'
    require(sha(data)==DATA_SHA and sha(split)==SPLIT_SHA,'Frozen input mismatch')
    audited={'comparison.csv':'e0b9c5644ef6c8ef1c2e50ed1f82fcb2a89d66f30cf8add791be576056b3ff26','fold_metrics.csv':'e8004eeb437a3400f73d8792f52f598a07b09369f56ae412cd9f6bdf588c397e','oof_predictions.csv':'6ce5cad027db094c53fbbf8092aee45f0203372546c6607dbf3ab4043d3f2ab1','protocol.json':'d76a7857a3ce983531172967636fe7e9afe02b1b1b15198c5cb5c853d0c574c6'}
    require(all(sha(expl/k)==v for k,v in audited.items()),'Exploration output differs from audited submission; do not overwrite or bypass')
    require(sha(ROOT/'results/ml/test_predictions.csv')=='764fb0d21b1b5bac0a27fac93970ab73a550d0e962dee648373b00da55c9f5af','RF v1 test predictions mismatch')
    s=pd.read_csv(split);d=pd.read_csv(data,usecols=['record_id','duplicate_group_id','price_vnd',*F]).merge(s,on=['record_id','duplicate_group_id'],validate='one_to_one').sort_values('record_id');tr=d[d.split=='development'].copy();te=d[d.split=='test'].copy()
    require(len(tr)==8840 and len(te)==2211 and not set(tr.duplicate_group_id)&set(te.duplicate_group_id),'Invalid split')
    o=pd.read_csv(expl/'oof_predictions.csv').set_index('record_id').loc[tr.record_id]; y=tr.price_vnd.to_numpy();require(np.array_equal(o.price_vnd.to_numpy(),y) and np.array_equal(o.cv_fold.to_numpy(),tr.cv_fold.to_numpy()),'OOF mismatch')
    require(o.index.is_unique and len(o)==8840 and np.isfinite(o.to_numpy()).all(),'Invalid OOF values')
    comparison={c:metrics(y,o[c].to_numpy()) for c in o.columns if c not in ['price_vnd','cv_fold']};require(min(comparison,key=lambda c:comparison[c]['mae_vnd'])==WINNER,'Unexpected winner; do not tune on holdout')
    out.mkdir(parents=True,exist_ok=True);models.mkdir(parents=True,exist_ok=True)
    dump(out/'deployment_selection.json',dict(winner=WINNER,criterion='min development OOF MAE',params=PARAMS,dataset_sha256=DATA_SHA,split_sha256=SPLIT_SHA,oof_sha256=sha(expl/'oof_predictions.csv'),audited_exploration_sha256=audited,evaluation_scope='Exploratory CV; old test already observed. No new independent test. Selection frozen before retrospective scoring.'))
    levels={'district_normalized':sorted(tr.district_normalized.unique()),'location_key':sorted((tr.district_normalized+' | '+tr.ward_normalized).unique())}
    model=lgb.LGBMRegressor(**PARAMS,n_jobs=args.jobs);model.fit(features(tr,levels),np.log(y/1e6/tr.area_m2.to_numpy()),categorical_feature=CATS)
    path=models/'lightgbm_model.txt';model.booster_.save_model(str(path));reloaded=lgb.Booster(model_file=str(path));meta=dict(category_levels=levels)
    pred=batch_price(reloaded,meta,te);require(np.allclose(pred,np.exp(model.predict(features(te,levels)))*te.area_m2.to_numpy()*1e6,rtol=1e-12),'Reload mismatch')
    ytest=te.price_vnd.to_numpy();old=pd.read_csv(ROOT/'results/ml/test_predictions.csv').set_index('record_id').loc[te.record_id];require(np.array_equal(old.price_vnd.to_numpy(),ytest),'RF test target mismatch');pold=old.prediction_vnd.to_numpy()
    rows=[]
    for name,p in [('RF_v1',pold),('LightGBM_v2',pred)]:
        rows.append(dict(model=name,scope='retrospective_same_holdout',**metrics(ytest,p)))
    pd.DataFrame(rows).to_csv(out/'retrospective_comparison.csv',index=False)
    te[['record_id','price_vnd']].assign(rf_v1=pold,lightgbm_v2=pred).to_csv(out/'retrospective_predictions.csv',index=False)
    bands=[('lt3',0,3e9),('3to5',3e9,5e9),('5to10',5e9,10e9),('ge10',10e9,np.inf)];sub=[];ratios={}
    for key,lo,hi in bands:
        mask=(ytest>=lo)&(ytest<hi)
        for name,p in [('RF_v1',pold),('LightGBM_v2',pred)]:sub.append(dict(model=name,band=key,**metrics(ytest[mask],p[mask])))
        pp=o[WINNER].to_numpy();mask=(pp>=lo)&(pp<hi);q=np.quantile(y[mask]/pp[mask],[.1,.9]);ratios[key]=dict(n=int(mask.sum()),q10=float(q[0]),q90=float(q[1]))
    pd.DataFrame(sub).to_csv(out/'retrospective_price_bands.csv',index=False)
    locations={}
    for (di,wa),g in tr.groupby(['district_normalized','ward_normalized']):locations.setdefault(di,{})[wa]=dict(n=len(g),area_min=float(g.area_m2.min()),area_max=float(g.area_m2.max()))
    meta.update(model_version='M5-v2',model_sha256=sha(path),dataset_version='dq-release-2026-12-03-v1',dataset_sha256=DATA_SHA,split_sha256=SPLIT_SHA,selection_sha256=sha(out/'deployment_selection.json'),lightgbm_version=lgb.__version__,python_version=platform.python_version(),target='log(price_vnd / 1e6 / area_m2)',unit='VND',development_rows=len(tr),locations=locations,area_range_m2=[float(tr.area_m2.min()),float(tr.area_m2.max())],room_ranges={c:[float(tr[c].min()),float(tr[c].max())] for c in ['bedrooms','bathrooms']},cv_metrics=comparison[WINNER],retrospective_test_metrics=metrics(ytest,pred),sensitivity_ratios=ratios,evaluation_scope='Reused old holdout; retrospective only. No new independent test.',source_qa='Provisional upstream source QA; single snapshot asking prices.')
    dump(models/'model_metadata.json',meta)
    m,meta=load_bundle(models);require(np.allclose(batch_price(m,meta,te),pred,rtol=1e-12),'Final reload mismatch')
    dump(out/'verification.json',dict(status='PASS',rows_development=len(tr),rows_retrospective=len(te),model_reload=True,model_sha256=sha(path),metrics=meta['retrospective_test_metrics']))
    print(pd.DataFrame(rows).to_string(index=False));print('PASS: M5-v2 refit and retrospective audit')
if __name__=='__main__':main()
