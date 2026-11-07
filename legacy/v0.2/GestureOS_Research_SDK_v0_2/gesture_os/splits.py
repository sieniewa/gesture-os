"""Group-disjoint splits; prevents participant/session leakage into test data."""
from collections import defaultdict
import random

def group_split(records, group_key='participant', test_fraction=0.2, seed=17):
    """Return train, test record lists, disjoint by an explicitly provided key.

    For unseen activity, call with group_key='activity'; for cross-user use
    'participant'; for cross-session use 'participant_session'.
    """
    if not 0 < test_fraction < 1:
        raise ValueError('test_fraction must be in (0,1)')
    groups = defaultdict(list)
    for record in records:
        if group_key not in record:
            raise ValueError(f'missing group key {group_key}')
        groups[str(record[group_key])].append(record)
    keys = sorted(groups)
    if len(keys) < 2:
        raise ValueError('need at least two distinct groups')
    random.Random(seed).shuffle(keys)
    n_test = max(1, min(len(keys)-1, round(len(keys)*test_fraction)))
    test_keys = set(keys[:n_test])
    train = [r for k in keys if k not in test_keys for r in groups[k]]
    test = [r for k in keys if k in test_keys for r in groups[k]]
    return train, test
