import numpy as np
import pytest
from film24_pixels import compare


@pytest.mark.parametrize('change',['good','late','missing','unrelated','overlap','wrong_count'])
def test_replacements(change):
    old=np.zeros((12,8,8),dtype='uint8')
    new=old.copy()
    new[3:5]=254
    new[5:8]=90
    edits=[(3,5,np.full_like(old[3:5],255)),(5,8,np.full_like(old[5:8],90))]
    if change=='good':
        result=compare(old,new,edits)
        assert result['peak_mean_error']==1 and result['patched']==5
        assert result['unchanged']==7 and not result['release_allowed']
        return
    if change=='late':new=np.roll(new,1,axis=0)
    if change=='missing':edits.pop()
    if change=='unrelated':new[10]=64
    if change=='overlap':edits.append(edits[0])
    if change=='wrong_count':new=new[:-1]
    with pytest.raises(ValueError):
        compare(old,new,edits)
