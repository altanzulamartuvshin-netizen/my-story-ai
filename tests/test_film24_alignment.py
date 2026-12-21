import numpy as np
import pytest
from film24_alignment import estimate

@pytest.mark.parametrize('ms',[-120,-80,0,80,120])
def test_mixed_audio_timing(ms):
    rng=np.random.default_rng(8)
    ref=rng.normal(0,.1,24000)
    mix=rng.normal(0,.012,72000)
    offset=24000+ms*24
    mix[offset:offset+len(ref)]+=ref*.6
    row=estimate(ref,mix,24000)
    assert row['lag_ms']==ms and row['review']==(abs(ms)>80)


def test_edge_and_silent_mix():
    ref=np.random.default_rng(7).normal(0,.1,18000)
    assert estimate(ref,ref,0)['lag_ms']==0
    row=estimate(ref,ref*0,0)
    assert row['review'] and row['lag_ms'] is None
    with pytest.raises(ValueError):estimate(ref*0,ref,0)
    with pytest.raises(ValueError):estimate(ref,ref,1)
