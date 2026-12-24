import hashlib,json,argparse,platform
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.ensemble import ExtraTreesRegressor,RandomForestRegressor
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from catboost import CatBoostRegressor
from lightgbm import LGBMRegressor
import sklearn,catboost,lightgbm
SEED=4142
F=['area_m2','district_normalized','ward_normalized','bedrooms','bathrooms']
SPECS=[('ward_median','median','unit',False,{}),('rf_area_location','rf','log',False,{'rooms':False}),('rf_unit','rf','log_unit',False,{}),('extra_trees_unit','extra','log_unit',False,{}),('cat_log','cat','log',False,{'depth':6,'iterations':500}),('cat_unit','cat','log_unit',False,{'depth':6,'iterations':500}),('cat_unit_deep','cat','log_unit',False,{'depth':8,'iterations':500}),('cat_unit_affordable','cat','log_unit',True,{'depth':6,'iterations':500}),('lgb_log','lgb','log',False,{'num_leaves':31,'objective':'regression'}),('lgb_unit','lgb','log_unit',False,{'num_leaves':31,'objective':'regression'}),('lgb_mae','lgb','raw',False,{'num_leaves':31,'objective':'regression_l1'}),('lgb_unit_mae','lgb','log_unit',False,{'num_leaves':31,'objective':'regression_l1'}),('lgb_unit_affordable','lgb','log_unit',True,{'num_leaves':31,'objective':'regression_l1'})]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def xform(d,rooms=True):
 x=d[F].copy();x['location_key']=x.district_normalized+' | '+x.ward_normalized
 return x if rooms else x.drop(columns=['bedrooms','bathrooms'])
def fit_predict(spec,tr,va,jobs):
 name,family,mode,weighted,params=spec;params=params.copy();rooms=params.pop('rooms',True)
 x=xform(tr,rooms);v=xform(va,rooms);y=tr.price_vnd.to_numpy()/1e6;a=x.area_m2.to_numpy();b=v.area_m2.to_numpy()
 if family=='median':
  tmp=x.assign(u=y/a);by=tmp.groupby('location_key').u.agg(['median','size']);districts=tmp.groupby('district_normalized').u.median();med=by.loc[by['size']>=10,'median'];return b*v.location_key.map(med).fillna(v.district_normalized.map(districts)).fillna(np.median(y/a)).to_numpy()*1e6
 t=np.log(y/a) if mode=='log_unit' else np.log(y) if mode=='log' else y
 w=np.where(y<3000,3.,np.where(y<5000,1.5,1.)) if weighted else None
 cats=['district_normalized','location_key'];x=x.drop(columns='ward_normalized');v=v.drop(columns='ward_normalized')
 if family=='cat':
  model=CatBoostRegressor(**params,learning_rate=.05,loss_function='RMSE',random_seed=SEED,thread_count=jobs,verbose=False,allow_writing_files=False,cat_features=cats);model.fit(x,t,sample_weight=w);p=model.predict(v)
 elif family=='lgb':
  for c in cats:
   levels=sorted(x[c].unique());x[c]=pd.Categorical(x[c],categories=levels);v[c]=pd.Categorical(v[c],categories=levels)
  model=LGBMRegressor(**params,n_estimators=400,learning_rate=.05,min_child_samples=20,reg_lambda=1,random_state=SEED,n_jobs=jobs,verbosity=-1,deterministic=True,force_col_wise=True);model.fit(x,t,sample_weight=w,categorical_feature=cats);p=model.predict(v)
 else:
  nums=[c for c in ['area_m2','bedrooms','bathrooms'] if c in x];prep=ColumnTransformer([('num',SimpleImputer(strategy='median',add_indicator=True),nums),('cat',OneHotEncoder(handle_unknown='ignore',sparse_output=False),['location_key'])]);cls=RandomForestRegressor if family=='rf' else ExtraTreesRegressor;model=Pipeline([('prep',prep),('reg',cls(n_estimators=100 if family=='rf' else 200,min_samples_leaf=3,max_features=.7,random_state=SEED,n_jobs=jobs))]);model.fit(x,t);p=model.predict(v)
 p=np.exp(p) if mode in ['log','log_unit'] else p
 if mode=='log_unit':p=p*b
 return np.maximum(1,p*1e6)
def metrics(y,p):
 e=p-y;low=y<3e9;aff=y<5e9
 return dict(mae_vnd=np.abs(e).mean(),rmse_vnd=np.sqrt(np.mean(e**2)),r2=1-(e**2).sum()/((y-y.mean())**2).sum(),mape_pct=np.mean(np.abs(e)/y)*100,bias_vnd=e.mean(),low_n=int(low.sum()),low_mae_vnd=np.abs(e[low]).mean(),low_mape_pct=np.mean(np.abs(e[low])/y[low])*100,low_bias_vnd=e[low].mean(),low_over_pct=np.mean(e[low]>0)*100,low_cross_3b_pct=np.mean(p[low]>=3e9)*100,under5_mae_vnd=np.abs(e[aff]).mean())
def main():
 p=argparse.ArgumentParser();p.add_argument('--data',default='data/processed/housing_clean.csv');p.add_argument('--splits',default='results/ml/split_assignments.csv');p.add_argument('--reference',default='results/ml/winner_oof_predictions.csv');p.add_argument('--out',default='results/ml_exploration');p.add_argument('--jobs',type=int,default=2);args=p.parse_args();out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
 assert sha(args.data)=='68aa055b325e06dbd627aaaa0f92174baec8dcdb070a762110be8f00622833fc';assert sha(args.splits)=='846edff256095386c81a8dc7a426274ad5ad95ba5fee47abe7b8a35170feebc7'
 s=pd.read_csv(args.splits);s=s[s.split=='development'];d=pd.read_csv(args.data,usecols=['record_id','duplicate_group_id','price_vnd',*F]);d=d.merge(s[['record_id','duplicate_group_id','cv_fold']],on=['record_id','duplicate_group_id'],validate='one_to_one').sort_values('record_id').reset_index(drop=True);assert len(d)==8840 and d.groupby('duplicate_group_id').cv_fold.nunique().max()==1
 ref=pd.read_csv(args.reference).set_index('record_id').reindex(d.record_id);y=d.price_vnd.to_numpy();assert np.array_equal(ref.actual_vnd.to_numpy(),y) and np.array_equal(ref.cv_fold.to_numpy(),d.cv_fold.to_numpy());base=ref.predicted_vnd.to_numpy();results=[];folds=[];allpred=d[['record_id','cv_fold','price_vnd']].copy()
 def record(name,pred):
  allpred[name]=pred;row={'candidate':name,**metrics(y,pred)};row['improvement_pct']=100*(1-row['mae_vnd']/np.abs(base-y).mean());results.append(row)
  for f in range(5):
   m=d.cv_fold.eq(f).to_numpy();folds.append({'candidate':name,'fold':f,**metrics(y[m],pred[m])})
  pd.DataFrame(results).sort_values('mae_vnd').to_csv(out/'comparison.csv',index=False);pd.DataFrame(folds).to_csv(out/'fold_metrics.csv',index=False);allpred.to_csv(out/'oof_predictions.csv',index=False);print(name,round(row['mae_vnd']/1e6,1),round(row['low_mae_vnd']/1e6,1),round(row['low_bias_vnd']/1e6,1),flush=True)
 (out/'protocol.json').write_text(json.dumps(dict(scope='exploratory development only; test excluded',dataset_sha=sha(args.data),split_sha=sha(args.splits),reference_sha=sha(args.reference),code_sha=sha(__file__),seed=SEED,specs=SPECS,environment=dict(python=platform.python_version(),sklearn=sklearn.__version__,catboost=catboost.__version__,lightgbm=lightgbm.__version__,numpy=np.__version__,pandas=pd.__version__)),indent=2))
 record('v1_rf_log_saved',base)
 for spec in SPECS:
  pred=np.full(len(d),np.nan)
  for f in range(5):
   m=d.cv_fold.eq(f).to_numpy();pred[m]=fit_predict(spec,d.loc[~m],d.loc[m],args.jobs)
  assert np.isfinite(pred).all();record(spec[0],pred)
 print('DONE',flush=True)
if __name__=='__main__':main()
