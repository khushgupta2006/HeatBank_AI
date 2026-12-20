import unittest
from dashboard import *
class Check(unittest.TestCase):
    def test_phase(self):
        for t in [25,35,55,57,59,65]:
            h=(2*(t-35)+180*np.clip((t-55)/4,0,1))*1200/3600
            self.assertAlmostEqual(temp(h,1200,180,57),t)
    def test_model(self):
        for name in options:
            a,t=run(z,models,name)
            self.assertAlmostEqual(a['captured'],a['useful']+a['loss']+a['end'])
            self.assertAlmostEqual(a['demand'],a['net']+a['pump']+a['controls']+a['backup'])
            self.assertTrue(all(0<=r['soc']<=100.0001 and r['preheat_C']<=60.001 for r in t))
    def test_no_hot_flow(self):
        self.assertEqual(run(z,models,flow=0)[0]['useful'],0)
    def test_no_leakage(self):
        b=z.copy();b[1:,4:]=0
        np.testing.assert_allclose(features(b)[0][0],features(z)[0][0])
    def test_dashboard(self):
        a=page({});b=page({'mass':['600'],'days':['2']})
        self.assertEqual(a.count('<svg'),11);self.assertNotEqual(a,b)
if __name__=='__main__':unittest.main()
