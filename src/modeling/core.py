"""Frozen release, deterministic group split, feature whitelist and estimators."""
import hashlib
import json
import platform
from pathlib import Path
import numpy as np
import pandas as pd
import scipy
import sklearn
import joblib
from sklearn.base import BaseEstimator, RegressorMixin, TransformerMixin
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.model_selection import GroupShuffleSplit, GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score, median_absolute_error

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/ml'
MODELS = ROOT / 'models'
FEATURES = ['area_m2', 'district_normalized', 'ward_normalized', 'bedrooms', 'bathrooms']
TARGET = 'price_vnd'
ID = 'record_id'
GROUP = 'duplicate_group_id'
NUM = ['area_m2', 'bedrooms', 'bathrooms']
CAT = ['district_normalized', 'ward_normalized']
FEATURE_SETS = {'full': FEATURES, 'area_district': FEATURES[:2], 'area_location': FEATURES[:3], 'area_rooms': [FEATURES[i] for i in (0,3,4)]}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)+'\n', encoding='utf-8')


def environment():
    return {'python': platform.python_version(), 'numpy': np.__version__, 'pandas': pd.__version__, 'scipy': scipy.__version__, 'sklearn': sklearn.__version__, 'joblib': joblib.__version__}


def code_hashes():
    return {p.name: sha(p) for p in sorted(Path(__file__).parent.glob('*.py'))}


def load_release(root=ROOT):
    root = Path(root)
    config = read_json(root/'config/ml_protocol.json')
    manifest = read_json(root/'data/processed/dataset_manifest.json')
    path = root/'data/processed/housing_clean.csv'
    entry = manifest['datasets']['housing']
    require(manifest['dataset_version']==config['dataset_version'], 'Wrong dataset release; do not edit the hash to bypass this.')
    require(manifest['schema_version']==config['schema_version'], 'Schema mismatch')
    require(manifest['housing_grouping_version']==config['grouping_version'], 'Grouping mismatch')
    require(manifest['csv_validation_passed'] is True, 'Upstream validation not passed')
    require(manifest['handoff_contract']['housing_split_group']==GROUP and manifest['handoff_contract']['group_is_feature'] is False, 'Group contract mismatch')
    require(sha(path)==entry['sha256']==config['dataset_sha256'], 'Housing hash mismatch')
    d = pd.read_csv(path, dtype={ID:str, GROUP:str, 'listing_id':str}, low_memory=False)
    require(len(d)==entry['rows'] and list(d.columns)==entry['columns'], 'Row/column mismatch')
    require(d['status'].eq('accepted').all(), 'Nonaccepted row')
    require(d[ID].notna().all() and d[ID].is_unique and d[GROUP].notna().all(), 'Invalid IDs/groups')
    require(d['administrative_reference'].eq(manifest['handoff_contract']['administrative_reference']).all(), 'Location reference mismatch')
    for col in [TARGET,*NUM]:
        d[col] = pd.to_numeric(d[col], errors='raise')
        require(np.isfinite(d[col].dropna()).all(), f'Nonfinite {col}')
    for col in [TARGET,'area_m2']:
        require(d[col].notna().all() and d[col].gt(0).all(), f'Invalid {col}')
    require(d[CAT].notna().all().all() and d[CAT].apply(lambda s:s.str.strip().ne('').all()).all(), 'Missing location')
    for col in ['bedrooms','bathrooms']:
        require(d[col].dropna().ge(0).all() and (d[col].dropna()%1==0).all(), f'Invalid {col}')
    return d.sort_values(ID).reset_index(drop=True), config, manifest


def make_split(d, seed=4142, test_size=.2, folds=5):
    dev, test = next(GroupShuffleSplit(n_splits=1,test_size=test_size,random_state=seed).split(d,groups=d[GROUP]))
    s = d[[ID,GROUP]].copy()
    s['split']='test'; s['cv_fold']=-1
    s.loc[dev,'split']='development'
    for fold, (_, val) in enumerate(GroupKFold(n_splits=folds).split(d.iloc[dev],groups=d.iloc[dev][GROUP])):
        s.loc[dev[val],'cv_fold']=fold
    check_split(d,s,folds)
    return s


def check_split(d,s,folds):
    require(s[ID].is_unique and set(s[ID])==set(d[ID]), 'Split IDs invalid')
    expected=d.set_index(ID)[GROUP]; actual=s.set_index(ID)[GROUP]
    require(expected.sort_index().equals(actual.sort_index()), 'Split group mismatch')
    require(set(s.split)=={'development','test'}, 'Bad split labels')
    require(s.groupby(GROUP).split.nunique().max()==1, 'Cross-split group leakage')
    require(s.loc[s.split=='test','cv_fold'].eq(-1).all(), 'Test in CV')
    dev=s[s.split=='development']
    require(set(dev.cv_fold)==set(range(folds)), 'Invalid CV folds')
    require(dev.groupby(GROUP).cv_fold.nunique().max()==1, 'Cross-fold group leakage')


def metrics(y,p):
    y=np.asarray(y,float); p=np.asarray(p,float)
    require(len(y)>0 and np.isfinite(p).all(), 'Nonfinite or empty predictions')
    return {'mae_vnd':float(mean_absolute_error(y,p)), 'rmse_vnd':float(np.sqrt(mean_squared_error(y,p))), 'r2':float(r2_score(y,p)) if len(y)>1 and np.ptp(y)>0 else None, 'median_ae_vnd':float(median_absolute_error(y,p)), 'mape_pct':float(100*np.mean(np.abs(y-p)/y)), 'bias_vnd':float(np.mean(p-y))}


class LocationFeatures(TransformerMixin, BaseEstimator):
    def fit(self, X, y=None): return self
    def transform(self,X):
        X=X.copy()
        if 'ward_normalized' in X and 'district_normalized' in X:
            X['location_key']=X['district_normalized']+' | '+X['ward_normalized']
        return X


class DistrictUnitMedian(RegressorMixin, BaseEstimator):
    """Train-only district unit prices; global fallback for unknown district."""
    def fit(self,X,y):
        u=np.asarray(y,float)/X['area_m2'].to_numpy(float)
        self.global_=float(np.median(u))
        self.by_district_=pd.DataFrame({'district':X['district_normalized'].to_numpy(),'u':u}).groupby('district').u.median().to_dict()
        return self
    def predict(self,X):
        return X['area_m2'].to_numpy(float)*X['district_normalized'].map(self.by_district_).fillna(self.global_).to_numpy(float)


class PositiveRegressor(RegressorMixin, BaseEstimator):
    """All reported predictions use the same positivity rule, fixed before CV."""
    def __init__(self, estimator): self.estimator=estimator
    def fit(self,X,y):
        self.estimator.fit(X,y); return self
    def predict(self,X): return np.maximum(1.,self.estimator.predict(X))


def candidate_specs():
    specs=[{'family':'global_median','target':'raw','params':{}},{'family':'district_unit_median','target':'raw','params':{}}]
    grid={'linear':[{}], 'ridge':[{'alpha':a} for a in (0.1,1,10,100)], 'tree':[{'max_depth':d,'min_samples_leaf':l} for d,l in ((6,10),(12,5),(None,10))], 'forest':[{'n_estimators':100,'max_depth':d,'min_samples_leaf':l,'max_features':f} for d,l,f in ((14,2,1.0),(None,3,0.7),(None,8,1.0))]}
    for family, params in grid.items():
        for mode in ('raw','log'):
            for p in params: specs.append({'family':family,'target':mode,'params':p})
    return [dict(s,features='full',candidate_id=f'c{i:02d}') for i,s in enumerate(specs)]


def build_model(spec,seed=4142,jobs=2):
    family=spec['family']; params=spec['params']; cols=FEATURE_SETS[spec['features']]
    if family=='global_median': return PositiveRegressor(DummyRegressor(strategy='median'))
    if family=='district_unit_median': return PositiveRegressor(DistrictUnitMedian())
    numeric=[c for c in NUM if c in cols]; cat=[c for c in CAT if c in cols]
    if 'ward_normalized' in cat: cat=['location_key']
    pre=ColumnTransformer([('num',Pipeline([('impute',SimpleImputer(strategy='median',add_indicator=True)),('scale',StandardScaler())]),numeric),('cat',OneHotEncoder(handle_unknown='ignore',sparse_output=False,drop='first' if family=='linear' else None),cat)],remainder='drop')
    cls={'linear':LinearRegression,'ridge':Ridge,'tree':DecisionTreeRegressor,'forest':RandomForestRegressor}[family]
    extra={'random_state':seed} if family in ('tree','forest') else {}
    if family=='forest': extra['n_jobs']=jobs
    reg=Pipeline([('location',LocationFeatures()),('preprocess',pre),('regressor',cls(**params,**extra))])
    if spec['target']=='log': est=TransformedTargetRegressor(regressor=reg,func=np.log1p,inverse_func=np.expm1)
    else: est=reg
    return PositiveRegressor(est)


def feature_frame(d,spec):
    return d.loc[:,FEATURE_SETS[spec['features']]]


def fingerprint(root=ROOT):
    return {'dataset_sha256':sha(root/'data/processed/housing_clean.csv'), 'manifest_sha256':sha(root/'data/processed/dataset_manifest.json'), 'protocol_sha256':sha(root/'config/ml_protocol.json'), 'split_sha256':sha(OUT/'split_assignments.csv'), 'code_sha256':code_hashes(), 'environment':environment()}


def load_split(d,config):
    s=pd.read_csv(OUT/'split_assignments.csv',dtype={ID:str,GROUP:str})
    check_split(d,s,config['cv_folds'])
    return d.merge(s[[ID,'split','cv_fold']],on=ID,validate='one_to_one',sort=False)
