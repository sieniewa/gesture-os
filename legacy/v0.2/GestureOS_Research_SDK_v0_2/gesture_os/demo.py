"""End-to-end numerical self-check on SYNTHETIC FK output, not sensed poses."""
import argparse
import json
from pathlib import Path
import numpy as np
from .kinematics import Geometry, forward_kinematics
from .schema import HandPose
from .metrics import evaluate_poses
from .adapters import CanonicalNPZAdapter

def generate(n=120, seed=7):
    rng=np.random.default_rng(seed)
    geom=Geometry()
    ref=[]; pred=[]
    for i in range(n):
        t=i/60
        q=np.array([0.18*np.sin(t*1.4+j/7) for j in range(20)])
        wrist=np.array([0.08*np.sin(t), 0.06*np.sin(0.6*t)])
        gt_pts=forward_kinematics(q,wrist,geom)
        estimated_q=q+rng.normal(0,np.deg2rad(1.5),20)
        estimated_pts=forward_kinematics(estimated_q,wrist,geom)
        stamp=i*int(1_000_000_000/60)
        ref.append(HandPose.all_valid(stamp,'right','wrist',gt_pts,q,source='synthetic_truth'))
        pred.append(HandPose.all_valid(stamp,'right','wrist',estimated_pts,estimated_q,source='synthetic_perturbation',provenance='inferred'))
    return ref,pred

def run(output):
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    ref,pred=generate()
    CanonicalNPZAdapter.write(output/'synthetic_reference.npz',ref)
    CanonicalNPZAdapter.write(output/'synthetic_prediction.npz',pred)
    report=evaluate_poses(ref,pred)
    report['dataset']='SYNTHETIC_FK_ONLY'
    report['hardware_tested']=False
    report['requirement_status']='UNTESTED_ON_REAL_DATA'
    report['warning']='These metrics are synthetic numerical tests and MUST NOT be reported as wearable sensing performance.'
    (output/'synthetic_evaluation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--output',default='examples/generated')
    a=p.parse_args()
    print(json.dumps(run(a.output),indent=2))

if __name__=='__main__':
    main()
