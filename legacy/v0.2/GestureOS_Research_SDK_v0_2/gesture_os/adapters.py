"""Conservative dataset adapters: never invent physical units or hand labels.

Only the canonical format is a complete HandPose loader. Other adapters index
source data or carry source-specific synchronization helpers until official
joint-angle and coordinate mappings have been validated.
"""
import csv
import json
from pathlib import Path
import numpy as np
from .schema import HandPose

class CanonicalNPZAdapter:
    """Load a GOS-standard batch from a trusted, locally generated NPZ.

    .npz keys: timestamp_ns (N,), handedness (scalar left/right),
    frame (scalar), landmarks_m (N,21,3), landmark_valid (N,21),
    joint_angles_rad (N,20), joint_valid (N,20).
    """
    @staticmethod
    def read(path):
        poses=[]
        with np.load(path, allow_pickle=False) as obj:
            required = {'timestamp_ns','handedness','frame','landmarks_m',
                        'landmark_valid','joint_angles_rad','joint_valid'}
            missing = required.difference(obj.files)
            if missing:
                raise ValueError(f'missing canonical NPZ keys: {sorted(missing)}')
            T = obj['timestamp_ns']
            for i in range(len(T)):
                poses.append(HandPose(
                    timestamp_ns=int(T[i]),
                    handedness=str(obj['handedness'].item()),
                    frame=str(obj['frame'].item()),
                    landmarks_m=obj['landmarks_m'][i],
                    landmark_valid=obj['landmark_valid'][i],
                    joint_angles_rad=obj['joint_angles_rad'][i],
                    joint_valid=obj['joint_valid'][i],
                    source='canonical_npz', provenance='inferred'))
        return poses

    @staticmethod
    def write(path, poses):
        if not poses:
            raise ValueError('cannot write an empty pose sequence')
        if len({p.frame for p in poses}) != 1 or len({p.handedness for p in poses}) != 1:
            raise ValueError('mixed frame/handedness sequences must be separated')
        np.savez_compressed(path, timestamp_ns=np.array([p.timestamp_ns for p in poses], dtype=np.int64),
            handedness=np.array(poses[0].handedness), frame=np.array(poses[0].frame),
            landmarks_m=np.stack([p.landmarks_m for p in poses]),
            landmark_valid=np.stack([p.landmark_valid for p in poses]),
            joint_angles_rad=np.stack([p.joint_angles_rad for p in poses]),
            joint_valid=np.stack([p.joint_valid for p in poses]))

class MediaPipeWorldAdapter:
    @staticmethod
    def from_world_landmarks(points_m, timestamps_ns, handedness):
        """Rebase MediaPipe *world* landmarks to wrist (0); NO frame rotation.

        The resulting 'mediapipe_axes_wrist_origin' coordinates are not yet in
        GOS anatomical axes. A calibrated proper rotation is required before
        evaluation against GOS FK. Image-normalized landmarks are NOT accepted.
        """
        pts = np.asarray(points_m, dtype=float)
        t = np.asarray(timestamps_ns)
        if pts.ndim != 3 or pts.shape[1:] != (21,3) or len(pts) != len(t):
            raise ValueError('expected metric world landmarks shape (N,21,3)')
        out=[]
        for arr,stamp in zip(pts,t):
            rebased = arr-arr[0]
            valid = np.all(np.isfinite(rebased), axis=1)
            rebased[~valid] = np.nan
            out.append(HandPose(int(stamp), handedness, 'mediapipe_axes_wrist_origin',
                                rebased, valid, source='mediapipe_world', provenance='inferred'))
        return out

class EMG2PoseIndexAdapter:
    """Metadata index only. Official joint parameterization is NOT GOS 20-DOF."""
    @staticmethod
    def read_metadata_csv(path):
        with open(path, newline='', encoding='utf-8-sig') as f:
            rows=list(csv.DictReader(f))
        required={'user','session','stage','side','split','generalization'}
        if rows and not required.issubset(rows[0]):
            raise ValueError('unexpected emg2pose metadata columns')
        return rows

class WatchHandEchoAdapter:
    """Processed WatchHand echo profile access and documented synchronization."""
    @staticmethod
    def load_profiles(path):
        # Dataset arrays are expected to be numeric and 2D; no pickle objects.
        arr=np.load(path, allow_pickle=False)
        if arr.ndim != 2:
            raise ValueError('WatchHand echo profiles must be a 2D array')
        return arr

    @staticmethod
    def ground_truth_time_to_echo_index(timestamp, config, session_idx):
        a=config['audio']; gt=config['ground_truth']; acfg=a['config']
        sample_rate=float(acfg['sampling_rate'])
        frame_length=float(acfg['frame_length'])
        audio_sync=float(a['syncing_poses'][session_idx])
        gt_sync=float(gt['syncing_poses'][session_idx])
        if sample_rate <= 0 or frame_length <= 0:
            raise ValueError('nonpositive sampling rate/frame length')
        return round(((float(timestamp)-gt_sync)*sample_rate+audio_sync)/frame_length)

    @staticmethod
    def load_config(path):
        with open(path, encoding='utf-8') as f:
            return json.load(f)

class ResearchDatasetManifest:
    """Explicitly non-operational adapter for not-yet-mapped source formats."""
    def __init__(self, technology, project, mapping_status='unverified'):
        self.technology=technology
        self.project=project
        self.mapping_status=mapping_status

    def to_gos_pose(self, *args, **kwargs):
        raise NotImplementedError(
            f'{self.project}: source skeleton, units, axis signs and timing must be validated before converting to GOS-Hand-1')

RESEARCH_MANIFESTS={
    'eit': ResearchDatasetManifest('EIT', 'EITPose'),
    'ultrasound': ResearchDatasetManifest('ultrasound', 'published wrist ultrasound studies'),
    'optical': ResearchDatasetManifest('optical', 'wrist optical research'),
}
