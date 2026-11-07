import numpy as np
from gesture_os.kinematics import Geometry, forward_kinematics, palm_in_wrist
from gesture_os.frames import Transform

def test_shape_and_wrist_anchor():
    p=forward_kinematics(np.zeros(20))
    assert p.shape == (21,3)
    assert np.allclose(p[0],0,atol=1e-12)

def test_segment_lengths_invariant():
    g=Geometry()
    rng=np.random.default_rng(1)
    for _ in range(12):
        q=rng.normal(0,.25,20)
        p=forward_kinematics(q,geometry=g)
        for finger,ids in [('thumb',[1,2,3,4]),('index',[5,6,7,8]),('middle',[9,10,11,12]),('ring',[13,14,15,16]),('little',[17,18,19,20])]:
            got=np.linalg.norm(np.diff(p[ids],axis=0),axis=1)
            assert np.allclose(got,g.segment_lengths_m[finger],atol=1e-11)

def test_index_moves_without_moving_little():
    q=np.zeros(20); original=forward_kinematics(q)
    q[4]=.8
    updated=forward_kinematics(q)
    assert np.linalg.norm(original[8]-updated[8])>.015
    assert np.allclose(original[17:21],updated[17:21])

def test_left_right_parity_at_neutral():
    a=forward_kinematics(np.zeros(20),handedness='right')
    b=forward_kinematics(np.zeros(20),handedness='left')
    assert np.allclose(a[:,0],-b[:,0]); assert np.allclose(a[:,1:],b[:,1:])

def test_wrist_rotation_is_proper():
    T=palm_in_wrist([.2,-.3])
    assert np.isclose(np.linalg.det(T.matrix[:3,:3]),1)
    assert np.allclose(T.matrix[:3,:3].T@T.matrix[:3,:3],np.eye(3))

def test_frame_compose_rejects_mismatch():
    T=palm_in_wrist()
    A=Transform('ring','room',np.eye(4))
    import pytest
    with pytest.raises(ValueError): T.then(A)
