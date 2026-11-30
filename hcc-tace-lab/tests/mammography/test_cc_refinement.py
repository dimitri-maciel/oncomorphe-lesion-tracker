import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from hcclab.mammography import cc_refinement as cc
from hcclab.mammography import digital_eye
from hcclab.mammography.server import analyze,handler


class CCRefinementTests(unittest.TestCase):
    def test_mlo_preserves_original_boxes_and_source_scores(self):
        original=[{"box":[.1,.2,.3,.4],"score":.6,"size_mm":[4.,4.]}]
        source=(object(),{})
        frame={"view":"MLO"}
        pixels=np.zeros((20,20),dtype=np.uint8)
        with patch.object(digital_eye,"proposals",return_value=original) as called:
            result=cc.proposals(pixels,frame,(source,{},{}))
        self.assertEqual(result[0]["box"],original[0]["box"])
        self.assertEqual(result[0]["size_mm"],original[0]["size_mm"])
        self.assertEqual(result[0]["source_score"],.6)
        called.assert_called_once_with(pixels,frame,source)

    def test_zero_baseline_capacity_skips_crop_and_verifier(self):
        raw=np.zeros((1,6,8400),dtype=np.float32)
        with patch.object(cc,"infer",return_value=(raw,(0,0,640,640))), \
                patch.object(cc,"crop_locations") as crop,patch.object(cc,"predict") as verifier:
            result=cc.proposals(np.zeros((20,20),dtype=np.uint8),{"view":"CC"},((object(),{}),{},{}))
        self.assertEqual(result,[])
        crop.assert_not_called()
        verifier.assert_not_called()

    def test_refinement_replaces_within_capacity_and_retains_strong_anchor(self):
        raw=np.zeros((1,6,8400),dtype=np.float32)
        for j,(x,score) in enumerate(((80,.8),(300,.3),(520,.2))):
            raw[0,:,j]=[x,320,40,40,score,.01]
        geometry=(0,0,640,640)
        full=digital_eye.decode(raw,geometry,0.,20)
        marks=[{**p,"baseline":j<5,"branch":"full","branch_rank":j+1} for j,p in enumerate(full)]
        blank=np.zeros_like(raw)
        with patch.object(cc,"infer",side_effect=[(raw,geometry)]+[(blank,geometry)]*4), \
                patch.object(cc,"crop_locations",return_value=(object(),[(0,0,20,20)]*3)), \
                patch.object(cc,"feature_matrix",return_value=(marks,np.zeros((3,33)))), \
                patch.object(cc,"predict",return_value=np.array([.01,.1,.99])):
            result=cc.proposals(np.zeros((20,20),dtype=np.uint8),
                                {"view":"CC","rows":20,"columns":20,"spacing":(.1,.1)},((object(),{}),{},{}))
        self.assertEqual(len(result),2)
        self.assertEqual(result[0]["box"],marks[0]["box"])
        self.assertTrue(result[0]["protected"])
        self.assertEqual(result[1]["box"],marks[2]["box"])

    def test_changed_forest_is_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            folder=root/"models";folder.mkdir()
            (folder/(cc.METHOD+".forest.json")).write_text('{}')
            (folder/(cc.METHOD+".json")).write_text(json.dumps({"method":cc.METHOD}))
            with patch.object(digital_eye,"detector",return_value=(object(),{"onnx_sha256":cc.SOURCE_ONNX_SHA256})):
                self.assertIsNone(cc.detector(root))

    def test_refined_request_never_silently_uses_a_different_detector(self):
        request_class=handler(SimpleNamespace(root=Path('missing')))
        request=request_class.__new__(request_class)
        with patch.object(request,"send_json") as send,patch.object(cc,"detector",return_value=None), \
                patch('hcclab.mammography.server.analyze') as inference:
            request.route('/api/cases/'+'a'*16+'/L-CC/analyze',{"detector":["digital_eye_refined"]})
        self.assertEqual(send.call_args.args[0],422)
        inference.assert_not_called()

    def test_analysis_runs_both_dates_with_refinement_provenance(self):
        pixels=np.zeros((200,200),dtype=np.uint8);pixels[15:185,15:185]=100
        frame={"path":Path('example'),"view":"CC","rows":200,"columns":200,"spacing":(.1,.1)}
        artifact={"method":cc.METHOD,"forest_sha256":cc.FOREST_SHA256}
        boxes=[{"box":[.2,.2,.4,.4],"score":.9,"size_mm":[4.,4.]}]
        with patch('hcclab.mammography.server.display_pixels',return_value=pixels), \
                patch.object(cc,"proposals",return_value=boxes) as inferred:
            result=analyze({"current":frame,"prior":frame},refined=((object(),{}),artifact,{}))
        self.assertEqual(inferred.call_count,2)
        self.assertEqual(result["method"],cc.METHOD)
        self.assertEqual(result["detector_artifact"],artifact)


if __name__=="__main__":
    unittest.main()
