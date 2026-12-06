import unittest, numpy as np, pandas as pd
from src.modeling_v2.predict import load_bundle,predict_price,batch_price
class TestV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.model,cls.meta=load_bundle()
    def predict(self,**kwargs):
        x=dict(area_m2=70,district_normalized='Hà Đông',ward_normalized='Hà Đông mới',bedrooms=2,bathrooms=2);x.update(kwargs);return predict_price(self.model,self.meta,**x)
    def test_price(self):
        r=self.predict();self.assertGreater(r['price_vnd'],0);self.assertLess(r['sensitivity_low_vnd'],r['sensitivity_high_vnd']);self.assertEqual(r['model_version'],'M5-v2')
    def test_missing(self): self.assertTrue(self.predict(bedrooms=None)['warnings'])
    def test_unknown(self):
        with self.assertRaises(ValueError): self.predict(ward_normalized='unknown')
    def test_invalid_area(self):
        with self.assertRaises(ValueError): self.predict(area_m2=0)
    def test_invalid_room(self):
        with self.assertRaises(ValueError): self.predict(bedrooms=2.5)
    def test_batch_matches_saved(self):
        from src.modeling_v2.predict import ROOT
        p=pd.read_csv(ROOT/'results/ml_v2/retrospective_predictions.csv');d=pd.read_csv(ROOT/'data/processed/housing_clean.csv').set_index('record_id').loc[p.record_id];np.testing.assert_allclose(batch_price(self.model,self.meta,d),p.lightgbm_v2,rtol=1e-11)
if __name__=='__main__':unittest.main()
