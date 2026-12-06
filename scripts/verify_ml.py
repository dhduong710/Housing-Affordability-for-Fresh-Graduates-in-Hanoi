"""Independent post-run consistency checks. Run from repo root: python -m scripts.verify_ml."""
from src.modeling.core import *
from src.modeling.predict import load_bundle,predict_price


def main():
    d,c,_=load_release(); d=load_split(d,c); test=d[d.split=='test']; dev=d[d.split=='development']
    sel=read_json(OUT/'selection.json'); done=read_json(OUT/'evaluation_complete.json')
    require(sel['fingerprint']==done['fingerprint']==fingerprint(),'Fingerprint changed')
    require(done['selection_sha256']==sha(OUT/'selection.json'),'Selection hash mismatch')
    require(done['comparison_sha256']==sha(OUT/'model_comparison.csv'),'Comparison hash mismatch')
    require(done['model_sha256']==sha(MODELS/'best_model.joblib'),'Model hash mismatch')
    cv=pd.read_csv(OUT/'cv_candidates.csv').sort_values(['mae_vnd','candidate_id']); require(len(cv)==24 and cv.candidate_id.is_unique,'Candidate count mismatch')
    require(cv.iloc[0].candidate_id==sel['winner']['candidate_id'],'Winner was not CV-best')
    folds=pd.read_csv(OUT/'cv_folds.csv'); require(len(folds)==24*c['cv_folds'] and not folds.duplicated(['candidate_id','fold']).any(),'Missing or duplicate fold result')
    require(set(folds.candidate_id)==set(cv.candidate_id),'Fold candidate mismatch')
    oof=pd.read_csv(OUT/'winner_oof_predictions.csv',dtype={ID:str}); require(oof[ID].is_unique and set(oof[ID])==set(dev[ID]),'OOF IDs mismatch')
    require(np.allclose(oof.actual_vnd, oof[ID].map(dev.set_index(ID)[TARGET])),'OOF labels mismatch')
    require(np.allclose(oof.cv_fold, oof[ID].map(dev.set_index(ID).cv_fold)),'OOF fold mismatch')
    require(np.isclose(metrics(oof.actual_vnd,oof.predicted_vnd)['mae_vnd'],cv.iloc[0].mae_vnd),'OOF MAE mismatch')
    comp=pd.read_csv(OUT/'model_comparison.csv'); require(len(comp)==6 and comp.selected.sum()==1,'Family comparison mismatch'); row=comp[comp.selected].iloc[0]; require(row.candidate_id==sel['winner']['candidate_id'],'Wrong selected family')
    p=pd.read_csv(OUT/'test_predictions.csv',dtype={ID:str,GROUP:str}); require(p[ID].is_unique and set(p[ID])==set(test[ID]),'Test IDs mismatch')
    test=test.set_index(ID).loc[p[ID]].reset_index(); require(np.allclose(test[TARGET],p[TARGET]),'Test labels mismatch')
    require(p[GROUP].equals(test[GROUP]),'Test groups mismatch')
    model,meta=load_bundle(); pred=model.predict(test[FEATURES]); require(np.allclose(pred,p.prediction_vnd),'Saved predictions mismatch')
    for k,v in metrics(test[TARGET],pred).items(): require(np.isclose(v,row[k]) and np.isclose(v,meta['test_metrics'][k]) and np.isclose(v,done['test_metrics'][k]),f'{k} mismatch')
    sub=pd.read_csv(OUT/'subgroup_metrics.csv'); require(sub.groupby('dimension').n.sum().eq(len(test)).all(),'Subgroup coverage mismatch')
    x=dev.dropna(subset=['bedrooms','bathrooms']).iloc[0]; result=predict_price(model,meta,**{k:x[k] for k in FEATURES}); require(result['price_vnd']>0,'Inference failed')
    for f in ['model_comparison.png','actual_vs_predicted.png','residuals.png','price_band_mae.png']: require((ROOT/'results/figures/ml'/f).stat().st_size>0,f'Missing {f}')
    print('PASS: frozen release, split, 24 candidates, 120 folds, OOF, selection, test predictions, metrics, subgroups, model reload, inference, figures.')
    print('Inference example:',result)

if __name__=='__main__': main()
