from pathlib import Path
import pytest
from film24_local_voice import preflight


@pytest.mark.parametrize('field,value', [('id',True),('id',0),('id',-1),('role','rabbit'),('text',''),('text','a'*352)])
def test_bad_voice_input(tmp_path,field,value):
    line={'id':1,'role':'girl','text':'Үлгэр'}
    with pytest.raises(ValueError):
        preflight(tmp_path,[{**line,field:value}])


def test_untrusted_files(tmp_path):
    line=dict(id=1,role='mother',text='Өглөө')
    (tmp_path/'config.json').write_text('{}')
    with pytest.raises(ValueError,match='different VITS'):
        preflight(tmp_path,[line])
    with pytest.raises(ValueError,match='line number'):
        preflight(tmp_path,[line,line])
