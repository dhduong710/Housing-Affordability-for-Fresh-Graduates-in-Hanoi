"""Stage 3: evaluate frozen CV representatives, never select on test."""
import argparse
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from threadpoolctl import threadpool_limits
from .core import *


def subgroup_table(test,p,threshold):
    d=test.copy(); d['prediction']=p
    d['price_band']=pd.cut(d[TARGET], [0,3e9,5e9,10e9,np.inf],labels=['<3bn','3–<5bn','5–<10bn','>=10bn'],right=False)
    d['area_band']=pd.cut(d.area_m2,[0,50,75,100,150,np.inf],labels=['<50','50–<75','75–<100','100–<150','>=150'],right=False)
    d['room_missing']=np.where(d[['bedrooms','bathrooms']].isna().any(axis=1),'missing','complete')
    rows=[]
    for col in ['price_band','area_band','district_normalized','room_missing']:
        for key,g in d.groupby(col,observed=True):
            rows.append(dict(dimension=col,group=str(key),n=len(g),low_support=len(g)<threshold,**metrics(g[TARGET],g.prediction)))
    return pd.DataFrame(rows)


def plots(comparison,test,p,sub):
    folder=ROOT/'results/figures/ml'; folder.mkdir(parents=True,exist_ok=True)
    fig,ax=plt.subplots(figsize=(9,5)); x=np.arange(len(comparison)); ax.bar(x-.18,comparison.cv_mae_vnd/1e6,.36,label='Development OOF'); ax.bar(x+.18,comparison.mae_vnd/1e6,.36,label='Locked test'); ax.set_xticks(x,comparison.family,rotation=25,ha='right'); ax.set_ylabel('MAE (million VND)'); ax.legend(); fig.tight_layout(); fig.savefig(folder/'model_comparison.png',dpi=180); plt.close(fig)
    y=test[TARGET].to_numpy()/1e9; pred=p/1e9
    fig,ax=plt.subplots(figsize=(6,6)); ax.scatter(y,pred,s=9,alpha=.3); lim=[min(y.min(),pred.min()),max(y.max(),pred.max())]; ax.plot(lim,lim,'--',color='gray'); ax.set_xscale('log'); ax.set_yscale('log'); ax.set(xlabel='Actual asking price (billion VND)',ylabel='Predicted asking price (billion VND)',title='Selected model — locked test'); fig.tight_layout(); fig.savefig(folder/'actual_vs_predicted.png',dpi=180); plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,5)); ax.scatter(y,pred-y,s=9,alpha=.3); ax.axhline(0,color='gray'); ax.set(xscale='log',xlabel='Actual asking price (billion VND, log scale)',ylabel='Prediction minus actual (billion VND)'); fig.tight_layout(); fig.savefig(folder/'residuals.png',dpi=180); plt.close(fig)
    b=sub[sub.dimension=='price_band']; fig,ax=plt.subplots(figsize=(7,4)); ax.bar(b.group,b.mae_vnd/1e6); ax.set(ylabel='MAE (million VND)',xlabel='Actual price band')
    for i,(_,row) in enumerate(b.iterrows()): ax.text(i,row.mae_vnd/1e6,f"n={row.n}",ha='center',va='bottom',fontsize=9)
    fig.tight_layout(); fig.savefig(folder/'price_band_mae.png',dpi=180); plt.close(fig)


def run(jobs=2):
    require(not (OUT/'evaluation_complete.json').exists(),'Final test already evaluated; preserve results')
    sel=read_json(OUT/'selection.json'); require(sel['fingerprint']==fingerprint(),'Frozen experiment changed; stop')
    require(sel['cv_candidates_sha256']==sha(OUT/'cv_candidates.csv') and sel['cv_folds_sha256']==sha(OUT/'cv_folds.csv'),'CV evidence changed')
    d,c,m=load_release(); d=load_split(d,c); dev=d[d.split=='development']; test=d[d.split=='test']; require(not set(dev[GROUP])&set(test[GROUP]),'Test leakage')
    winner=sel['winner']; cv=pd.read_csv(OUT/'cv_candidates.csv').set_index('candidate_id'); rows=[]; winner_model=None; winner_pred=None
    for spec in sel['family_representatives']:
        model=build_model(spec,c['seed'],jobs); model.fit(feature_frame(dev,spec),dev[TARGET]); p=model.predict(feature_frame(test,spec))
        rows.append(dict(family=spec['family'],candidate_id=spec['candidate_id'],target=spec['target'],params=json.dumps(spec['params'],sort_keys=True),selected=spec==winner,cv_mae_vnd=float(cv.loc[spec['candidate_id'],'mae_vnd']),n=len(test),**metrics(test[TARGET],p)))
        if spec==winner: winner_model=model; winner_pred=p
    require(winner_model is not None,'Winner missing'); comparison=pd.DataFrame(rows).sort_values('cv_mae_vnd'); comparison.to_csv(OUT/'model_comparison.csv',index=False)
    preds=test[[ID,GROUP,*FEATURES,TARGET]].copy(); preds['prediction_vnd']=winner_pred; preds['residual_vnd']=winner_pred-test[TARGET].to_numpy(); preds['absolute_error_vnd']=np.abs(preds.residual_vnd); preds.to_csv(OUT/'test_predictions.csv',index=False); preds.nlargest(30,'absolute_error_vnd').to_csv(OUT/'largest_errors.csv',index=False)
    sub=subgroup_table(test,winner_pred,c['low_support_threshold']); sub.to_csv(OUT/'subgroup_metrics.csv',index=False)
    rng=np.random.default_rng(c['seed']); base=metrics(test[TARGET],winner_pred)['mae_vnd']; importance=[]
    for label,cols in [('area',['area_m2']),('location',['district_normalized','ward_normalized']),('bedrooms',['bedrooms']),('bathrooms',['bathrooms'])]:
        changes=[]
        for _ in range(5):
            x=test[FEATURES].copy(); x[cols]=x[cols].iloc[rng.permutation(len(x))].to_numpy(); changes.append(metrics(test[TARGET],winner_model.predict(x))['mae_vnd']-base)
        importance.append({'feature_group':label,'mae_increase_mean_vnd':float(np.mean(changes)),'mae_increase_std_vnd':float(np.std(changes,ddof=1))})
    pd.DataFrame(importance).sort_values('mae_increase_mean_vnd',ascending=False).to_csv(OUT/'permutation_importance.csv',index=False)
    MODELS.mkdir(exist_ok=True); modelpath=MODELS/'best_model.joblib'; joblib.dump(winner_model,modelpath,compress=3)
    require(np.allclose(joblib.load(modelpath).predict(test[FEATURES]),winner_pred),'Serialization mismatch')
    locations={}
    for (di,wa),g in dev.groupby(CAT): locations.setdefault(di,{})[wa]={'n':len(g),'area_min':float(g.area_m2.min()),'area_max':float(g.area_m2.max())}
    meta={'dataset_version':c['dataset_version'],'dataset_sha256':c['dataset_sha256'],'schema_version':c['schema_version'],'grouping_version':c['grouping_version'],'administrative_reference':m['handoff_contract']['administrative_reference'],'source_qa':m['source_qa'],'winner':winner,'features':FEATURES,'target':'price_vnd','unit':'VND','test_metrics':metrics(test[TARGET],winner_pred),'development_rows':len(dev),'test_rows':len(test),'low_support_threshold':c['low_support_threshold'],'locations':locations,'area_range_m2':[float(dev.area_m2.min()),float(dev.area_m2.max())],'room_ranges':{k:[float(dev[k].min()),float(dev[k].max())] for k in ('bedrooms','bathrooms')},'environment':environment(),'model_sha256':sha(modelpath),'selection_sha256':sha(OUT/'selection.json')}
    write_json(MODELS/'model_metadata.json',meta); plots(comparison,test,winner_pred,sub)
    devpairs=set(zip(dev[CAT[0]],dev[CAT[1]])); unknown=sum((a,b) not in devpairs for a,b in zip(test[CAT[0]],test[CAT[1]]))
    coverage={'test_unseen_district_ward_rows':unknown,'test_missing_rooms':int(test[['bedrooms','bathrooms']].isna().any(axis=1).sum()),'test_price_under_3bn':int(test[TARGET].lt(3e9).sum())}; write_json(OUT/'test_coverage.json',coverage)
    lines=['# ML & Evaluation — Member 5','',f"Release: `{c['dataset_version']}`; seed {c['seed']}; development {len(dev)} / test {len(test)}. Target: advertised price in VND, not transaction price.",'',f"Winner selected by pooled development OOF MAE: **{winner['family']} ({winner['target']}, {winner['params']})**.",'','| Model | Target | CV MAE (million VND) | Test MAE (million VND) | Test RMSE (million VND) | Test R² | Selected by CV |','|---|---|---:|---:|---:|---:|---|']
    for row in comparison.itertuples(): lines.append(f'| {row.family} | {row.target} | {row.cv_mae_vnd/1e6:.2f} | {row.mae_vnd/1e6:.2f} | {row.rmse_vnd/1e6:.2f} | {row.r2:.4f} | {"Yes" if row.selected else "No"} |')
    lines+=['','## Error analysis','', '| Actual price band | n | MAE (million VND) | Bias (million VND) |','|---|---:|---:|---:|']
    for row in sub[sub.dimension=='price_band'].itertuples(): lines.append(f'| {row.group} | {row.n} | {row.mae_vnd/1e6:.2f} | {row.bias_vnd/1e6:.2f} |')
    lines+=['',f"Unseen location pairs in test: {unknown}. Low support groups (<{c['low_support_threshold']} rows) are flagged in subgroup_metrics.csv. See largest_errors.csv, feature_ablation.csv (development only), and permutation_importance.csv (post-selection diagnostics; not causal).",'','## Limitations','- Group IDs are suspected-duplicate controls, not verified apartment identities. No cross-source, out-of-time or unseen-project validation.','- One portal/snapshot; source QA is provisional. Full-snapshot descriptive EDA existed before split; test is held out from this ML selection, not external.','- MAE describes average error, not an individual prediction interval. No price forecast or mortgage approval.','- Nonpositive predictions are clipped to 1 VND, identically for CV/test/inference. No target-derived inputs.','- All learned models fit imputation, scaling and encoding inside training folds. Ablation uses fixed best learned-family settings and is diagnostic only.','', '## Reproduction','See README_ML.md and results/ml/*.csv. Libraries: NumPy, pandas, scikit-learn, SciPy, Matplotlib, joblib, threadpoolctl.','']
    (ROOT/'reports').mkdir(exist_ok=True); (ROOT/'reports/ml_evaluation.md').write_text('\n'.join(lines),encoding='utf-8')
    write_json(OUT/'evaluation_complete.json',{'fingerprint':fingerprint(),'selection_sha256':sha(OUT/'selection.json'),'model_sha256':sha(modelpath),'comparison_sha256':sha(OUT/'model_comparison.csv'),'winner':winner,'test_metrics':meta['test_metrics']})
    print(comparison[['family','target','selected','cv_mae_vnd','mae_vnd','rmse_vnd','r2']].to_string(index=False))


def main():
    p=argparse.ArgumentParser(); p.add_argument('--jobs',type=int,default=2); a=p.parse_args(); require(a.jobs>=1,'jobs must be positive')
    with threadpool_limits(limits=1): run(a.jobs)

if __name__=='__main__': main()
