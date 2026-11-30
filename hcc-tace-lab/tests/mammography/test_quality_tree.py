import unittest

import numpy as np

from hcclab.mammography.quality_tree import predict


class QualityTreeTests(unittest.TestCase):
    def model(self):
        return {"features":1,"baseline":.2,"trees":[{
            "value":[0.,-.1,.3],"feature":[0,0,0],"threshold":[.5,0.,0.],
            "left":[1,0,0],"right":[2,0,0],"leaf":[0,1,1]}]}

    def test_numeric_split_includes_threshold_and_accumulates_leaves(self):
        np.testing.assert_allclose(predict([[.49],[.5],[.51]],self.model()),[.1,.1,.5])

    def test_wrong_feature_count_and_nonfinite_values_are_rejected(self):
        for x in ([[.1,.2]],[[float("nan")]],[[float("inf")]]):
            with self.assertRaises(ValueError):
                predict(x,self.model())

    def test_cyclic_model_terminates_with_error(self):
        model=self.model()
        model["trees"][0]["left"][0]=0
        with self.assertRaises(ValueError):
            predict([[.1]],model)

    def test_binary_classifier_uses_logistic_link(self):
        model=self.model()
        model["baseline"]=0.
        model["link"]="logistic"
        np.testing.assert_allclose(predict([[.1],[.9]],model),1/(1+np.exp(-np.array([-.1,.3]))))


if __name__=="__main__":
    unittest.main()
