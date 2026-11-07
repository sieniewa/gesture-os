import json
import numpy as np
import pytest
from gesture_os.adapters import (CanonicalNPZAdapter, MediaPipeWorldAdapter,
    EMG2PoseIndexAdapter, WatchHandEchoAdapter, RESEARCH_MANIFESTS)
from gesture_os.demo import generate
from gesture_os.splits import group_split

def test_npz_roundtrip(tmp_path):
    a,b=generate(n=7)
    path=tmp_path/'poses.npz'
    CanonicalNPZAdapter.write(path,a)
    recovered=CanonicalNPZAdapter.read(path)
    assert len(recovered)==7
    assert np.allclose(a[3].landmarks_m,recovered[3].landmarks_m)
    assert recovered[3].timestamp_ns==a[3].timestamp_ns

def test_mediapipe_world_rebased_only():
    pts=np.zeros((2,21,3))
    pts[:,:,0]=0.4
    pts[:,0,:]=[.45,.33,.22]
    result=MediaPipeWorldAdapter.from_world_landmarks(pts,[1,2],'left')
    assert np.allclose(result[0].landmarks_m[0],[0,0,0])
    assert result[0].frame=='mediapipe_axes_wrist_origin'
    assert not result[0].joint_valid.any()

def test_watchhand_sync_formula():
    config={'audio':{'config':{'sampling_rate':48000,'frame_length':600},'syncing_poses':[270]},
            'ground_truth':{'syncing_poses':[33]}}
    assert WatchHandEchoAdapter.ground_truth_time_to_echo_index(33,config,0)==0
    assert WatchHandEchoAdapter.ground_truth_time_to_echo_index(34,config,0)==80

def test_emg2pose_metadata_index(tmp_path):
    p=tmp_path/'metadata.csv'
    p.write_text('user,session,stage,side,split,generalization\n1,2,grasp,right,test,user\n')
    result=EMG2PoseIndexAdapter.read_metadata_csv(p)
    assert result[0]['generalization']=='user'

def test_unimplemented_mapping_never_guesses():
    with pytest.raises(NotImplementedError): RESEARCH_MANIFESTS['eit'].to_gos_pose()

def test_split_disjoint():
    rows=[{'participant':str(i//3),'participant_session':str(i//3)+'_'+str(i%3),'activity':'move'} for i in range(60)]
    a,b=group_split(rows,group_key='participant',test_fraction=.2)
    assert {r['participant'] for r in a}.isdisjoint({r['participant'] for r in b})
    assert len(a)+len(b)==len(rows)
