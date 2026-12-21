import pytest
from PIL import Image
from film_sunroom_export import validate_frames,subtitle,export


def test_export_never_overwrites(tmp_path):
    old=tmp_path/'existing.mp4'
    old.write_bytes(b'original')
    with pytest.raises(ValueError,match='new .mp4'):
        export(tmp_path,tmp_path,old)
    assert old.read_bytes()==b'original'


def test_no_timing_injection():
    assert '00:00:01,420' in subtitle('Авъя аа!')
    for text in ['line\n2','<b>','{bad}', 'line\r2']:
        with pytest.raises(ValueError):
            subtitle(text)


def test_frame_checks(tmp_path):
    with pytest.raises(ValueError,match='missing'):
        validate_frames(tmp_path)
    p=tmp_path/'0001.png'
    Image.new('RGB',(320,180)).save(p)
    with pytest.raises(ValueError,match='invalid'):
        validate_frames(tmp_path)
    Image.new('RGB',(960,540)).save(p)
    q=tmp_path/'0002.png'
    q.write_bytes(p.read_bytes())
    with pytest.raises(ValueError,match='repeated'):
        validate_frames(tmp_path)
    Image.new('RGB',(1920,1080)).save(q)
    with pytest.raises(ValueError,match='mixed'):
        validate_frames(tmp_path)
