import pytest
from film24_timing import timeline,check_pair

def sample():
    def packet(track,pts,length):
        return dict(stream_index=track,pts=pts,duration=length)
    return dict(streams=[dict(codec_name=k,time_base='1/48000') for k in ('h264','aac','mov_text')],
        packets=[packet(0,i*2000,2000) for i in (0,2,1)] +
                [packet(1,-1024,1024),packet(1,0,3000),packet(1,3000,3000),packet(2,0,2000),packet(2,2000,3000)])

def test_presentation_order_and_priming():
    a,s=timeline(sample(),3)
    assert (len(a),len(s))==(3,2)

@pytest.mark.parametrize('index,field,value',[
    (1,'pts',2000),(2,'pts',2001),(2,'duration',1999),(4,'pts',10),
    (5,'pts',2999),(5,'duration',2998),(6,'duration',0),(7,'pts',1999),
    (7,'duration',4010),(3,'stream_index',3)])
def test_reject_timing_errors(index,field,value):
    probe=sample()
    probe['packets'][index][field]=value
    with pytest.raises(ValueError):
        timeline(probe,3)

def test_subtitle_change_even_if_both_valid(monkeypatch):
    changed=sample()
    changed['packets'][-1]['pts']+=100
    monkeypatch.setattr('film24_timing.inspect',lambda path,n:timeline(changed if path=='new' else sample(),n))
    with pytest.raises(ValueError,match='changed'):
        check_pair('old','new',3)
