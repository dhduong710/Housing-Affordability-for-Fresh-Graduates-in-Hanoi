"""Stage 2: development-only CV; persist selections before test evaluation."""
import argparse
from threadpoolctl import threadpool_limits
from .core import *


def cv_spec(d,spec,c,jobs):
    rows=[]; predictions=[]
    for fold in range(c['cv_folds']):
        tr=d[d.cv_fold!=fold]; va=d[d.cv_fold==fold]
        require(not set(tr[GROUP])&set(va[GROUP]),'CV leakage')
        model=build_model(spec,c['seed'],jobs)
        model.fit(feature_frame(tr,spec),tr[TARGET]); p=model.predict(feature_frame(va,spec))
        rows.append(dict(candidate_id=spec['candidate_id'],fold=fold,n=len(va),**metrics(va[TARGET],p)))
        predictions.append(pd.DataFrame({ID:va[ID], 'actual_vnd':va[TARGET], 'predicted_vnd':p, 'cv_fold':fold}))
    oof=pd.concat(predictions,ignore_index=True)
    require(oof[ID].is_unique and set(oof[ID])==set(d[ID]),'OOF coverage mismatch')
    result=dict(candidate_id=spec['candidate_id'],family=spec['family'],target=spec['target'],features=spec['features'],params=json.dumps(spec['params'],sort_keys=True),**metrics(oof.actual_vnd,oof.predicted_vnd),fold_mae_std_vnd=float(np.std([r['mae_vnd'] for r in rows],ddof=1)))
    return result,rows,oof


def run(jobs=2):
    require(not (OUT/'selection.json').exists(),'Selection already frozen; do not overwrite it')
    require(not (OUT/'evaluation_complete.json').exists(),'Test has been evaluated; do not retune')
    d,c,_=load_release(); d=load_split(d,c); dev=d[d.split=='development'].copy()
    require(len(dev)>0 and dev.cv_fold.ge(0).all(),'Invalid development set')
    specs=candidate_specs(); all_rows=[]; all_folds=[]; oofs={}
    for spec in specs:
        row,folds,oof=cv_spec(dev,spec,c,jobs)
        all_rows.append(row); all_folds.extend(folds); oofs[spec['candidate_id']]=oof
        print(f"{spec['candidate_id']} {spec['family']:22} {spec['target']:3} MAE={row['mae_vnd']/1e6:,.2f} million VND",flush=True)
    table=pd.DataFrame(all_rows).sort_values(['mae_vnd','candidate_id'])
    table.to_csv(OUT/'cv_candidates.csv',index=False)
    pd.DataFrame(all_folds).to_csv(OUT/'cv_folds.csv',index=False)
    best_ids=table.drop_duplicates('family').candidate_id.tolist()
    chosen=[s for s in specs if s['candidate_id'] in best_ids]
    winner=next(s for s in specs if s['candidate_id']==table.iloc[0].candidate_id)
    # Ablation: best learned model only; fixed hyperparameters and identical development folds.
    learned=table[~table.family.isin(['global_median','district_unit_median'])].iloc[0]
    ab_base=next(s for s in specs if s['candidate_id']==learned.candidate_id)
    ab=[dict(learned)]; ab_folds=[]
    for fs in ('area_district','area_location','area_rooms'):
        spec=dict(ab_base,features=fs,candidate_id='ab_'+fs)
        row,folds,_=cv_spec(dev,spec,c,jobs); ab.append(row); ab_folds.extend(folds)
    pd.DataFrame(ab).to_csv(OUT/'feature_ablation.csv',index=False)
    pd.DataFrame(ab_folds).to_csv(OUT/'ablation_folds.csv',index=False)
    oofs[winner['candidate_id']].to_csv(OUT/'winner_oof_predictions.csv',index=False)
    # Ablation is diagnostic only: final winner is predeclared full-feature comparison.
    selection={'fingerprint':fingerprint(),'primary_metric':'pooled OOF MAE in VND','tie_break':'candidate_id ascending','winner':winner,'family_representatives':chosen,'ablation_reference':ab_base,'ablation_diagnostic_only':True,'winner_oof_metrics':{k:float(table.iloc[0][k]) for k in ('mae_vnd','rmse_vnd','r2','median_ae_vnd','mape_pct','bias_vnd')},'cv_candidates_sha256':sha(OUT/'cv_candidates.csv'),'cv_folds_sha256':sha(OUT/'cv_folds.csv')}
    write_json(OUT/'selection.json',selection)
    print('Selection frozen:',winner,flush=True)


def main():
    p=argparse.ArgumentParser(); p.add_argument('--jobs',type=int,default=2); a=p.parse_args()
    require(a.jobs>=1,'jobs must be positive')
    with threadpool_limits(limits=1): run(a.jobs)

if __name__=='__main__': main()
