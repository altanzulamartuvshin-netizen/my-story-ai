"""Offline draft voice generation. Preinstall the pinned Mongolian VITS files.

Source: https://huggingface.co/Bokhbat/mongolian-vits-tts
Tested with Python 3.12, torch and torchaudio 2.7.1 CPU, coqui-tts 0.27.5,
transformers 4.57.6, numpy, scipy, six and soundfile. No model downloads.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

CHECKSUMS = {
    'config.json': '706b3bfaa9d3b3e772e67416f823c3dc755629060b303f3950af1327064f16af',
    'speakers.pth': 'e5018657a857508e7523efa36dcfc08936dd0d19b282ae303868752b83143d06',
    'best_model.pth': '3b58dc4f2481a9338a0679e9bb15c22d5c5ad785deb270796cc4abe7f58f47b4',
}
VOICES = {'girl':3, 'mother':2}


def checksum(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def preflight(root, lines):
    if not isinstance(lines,list) or not 1 <= len(lines) <= 100:
        raise ValueError('expected 1 to 100 lines')
    seen=set()
    for item in lines:
        if not isinstance(item,dict) or set(item)!={'id','role','text'}:
            raise ValueError('invalid draft line')
        i=item['id']
        if type(i) is not int or not 1<=i<=999 or i in seen:
            raise ValueError('invalid line number')
        seen.add(i)
        if item['role'] not in VOICES:
            raise ValueError('no reviewed voice mapping for role')
        if not isinstance(item['text'],str) or not 1<=len(item['text'])<=350:
            raise ValueError('invalid length')
        if not re.search('[А-Яа-яЁёҮүӨө]',item['text']):
            raise ValueError('expected Mongolian text')
    for key,expected in CHECKSUMS.items():
        path=root/key
        if path.is_symlink() or not path.is_file() or checksum(path)!=expected:
            raise ValueError('missing or different VITS asset: '+key)


def generate(root,lines,output):
    preflight(root,lines)
    if output.exists():
        raise FileExistsError(output)
    os.environ['HF_HUB_OFFLINE']='1'
    os.environ['TRANSFORMERS_OFFLINE']='1'
    import numpy as np
    import torch
    import soundfile as sf
    from scipy.signal import resample_poly
    from TTS.tts.configs.vits_config import VitsConfig
    from TTS.tts.models.vits import Vits
    torch.set_num_threads(4)
    cfg=VitsConfig()
    cfg.load_json(str(root/'config.json'))
    cfg.model_args.speakers_file=cfg.speakers_file=str(root/'speakers.pth')
    cfg.model_args.use_speaker_embedding=cfg.use_speaker_embedding=True
    cfg.model_args.init_discriminator=False
    model=Vits.init_from_config(cfg)
    state=torch.load(root/'best_model.pth',map_location='cpu',weights_only=True,mmap=True)
    missing,extra=model.load_state_dict(state['model'],strict=False)
    if missing or any(not k.startswith('disc.') for k in extra):
        raise ValueError('unexpected model state')
    model.eval()
    model.inference_noise_scale_dp=.22
    model.inference_noise_scale=.48
    model.length_scale=.92
    output.mkdir(mode=0o700)
    results=[]
    for item in lines:
        i,role=item['id'],item['role']
        text=item['text'].replace('Авъя','Авья')
        if any(ch not in cfg.characters.characters+cfg.characters.punctuations for ch in text):
            raise ValueError('normalize unsupported symbols before generation')
        torch.manual_seed(600+i)
        tokens=model.tokenizer.text_to_ids(text)
        with torch.inference_mode():
            result=model.inference(torch.tensor([tokens]),{'speaker_ids':torch.tensor([VOICES[role]])})
        x=result['model_outputs'].flatten().cpu().numpy()
        y=resample_poly(x,160,147)
        if not np.isfinite(y).all() or not 9600<=len(y)<=720000 or np.std(y)<.001:
            raise ValueError('review waveform or split long line')
        file=output/('%02d.local.wav'%i)
        sf.write(file,y,24000,subtype='PCM_16')
        results.append(dict(id=i,role=role,speaker=VOICES[role],samples=len(y),wav_sha256=checksum(file)))
    (output/'voice_draft.json').write_text(json.dumps(dict(release_allowed=False,lines=results)))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('assets','lines','output'):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    generate(args.assets,json.loads(args.lines.read_bytes()),args.output)
