import unittest
import numpy as np
import pandas as pd
from src.modeling.core import *
from src.modeling.predict import predict_price

class TestML(unittest.TestCase):
    def setUp(self):
        self.d=pd.DataFrame({ID:[str(i) for i in range(30)],GROUP:[str(i//2) for i in range(30)],'area_m2':np.arange(30)+50.,'district_normalized':['A','B']*15,'ward_normalized':['W']*30,'bedrooms':[2.,np.nan]*15,'bathrooms':[1.,2.]*15,TARGET:(np.arange(30)+50.)*1e7})
    def test_split(self):
        s=make_split(self.d); check_split(self.d,s,5); self.assertTrue(s.equals(make_split(self.d)))
    def test_split_tamper(self):
        s=make_split(self.d); s.loc[1,'split']='test' if s.loc[0,'split']=='development' else 'development'
        with self.assertRaises(ValueError): check_split(self.d,s,5)
    def test_baseline(self):
        e=DistrictUnitMedian().fit(self.d[FEATURES],self.d[TARGET]); x=self.d[FEATURES].iloc[:1].copy(); x['district_normalized']='unknown'; self.assertAlmostEqual(e.predict(x)[0],5e8)
    def test_features(self):
        spec=candidate_specs()[2]; self.assertEqual(list(feature_frame(self.d,spec)),FEATURES); self.assertNotIn(TARGET,FEATURES); self.assertNotIn(GROUP,FEATURES)
    def test_all_families(self):
        for family in set(s['family'] for s in candidate_specs()):
            for mode in ('raw','log'):
                s=next((s for s in candidate_specs() if s['family']==family and s['target']==mode),None)
                if s is None: continue
                e=build_model(s,jobs=1).fit(self.d[FEATURES],self.d[TARGET]); x=self.d[FEATURES].iloc[:2].copy(); x['ward_normalized']='new'; p=e.predict(x); self.assertTrue(np.isfinite(p).all() and (p>0).all())
    def test_metrics(self):
        m=metrics([100.,200.],[110.,180.]); self.assertEqual(m['mae_vnd'],15.); self.assertAlmostEqual(m['bias_vnd'],-5.)
    def test_inference(self):
        e=DistrictUnitMedian().fit(self.d[FEATURES],self.d[TARGET]); meta={'locations':{'A':{'W':{'n':15,'area_min':50,'area_max':78}}},'area_range_m2':[50,79],'room_ranges':{'bedrooms':[1,4],'bathrooms':[1,3]},'low_support_threshold':30,'winner':{'family':'district_unit_median'},'dataset_version':'test','test_metrics':{'mae_vnd':1.}}
        r=predict_price(e,meta,area_m2=60,district_normalized='A',ward_normalized='W'); self.assertEqual(r['price_vnd'],6e8); self.assertTrue(r['warnings'])
        with self.assertRaises(ValueError): predict_price(e,meta,area_m2=60,district_normalized='A',ward_normalized='X')
    def test_release(self):
        d,c,m=load_release(); self.assertEqual(len(d),m['datasets']['housing']['rows']); self.assertEqual(c['dataset_version'],m['dataset_version'])

if __name__=='__main__': unittest.main()
