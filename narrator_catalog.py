"""Eleven v4 Turbo narrator shortlist. No network calls, credits or release approval."""
from html import escape
import base64
import json
from urllib.parse import urlencode

MODEL_ID = 'eleven_v4_turbo'
LANGUAGE_CODE = 'mn'
OUTPUT_FORMAT = 'mp3_44100_128'
DEFAULT_VOICE = 'F05'
DEFAULT_STYLE = 'warm'
STYLE_TAGS = {'warm': '[warmly]', 'sleep': '[softly]', 'adventure': '[excited]'}
STYLE_LABELS = {'warm': '\u0414\u0443\u043b\u0430\u0430\u0445\u0430\u043d \u04af\u043b\u0433\u044d\u0440', 'sleep': '\u041d\u0430\u043c\u0443\u0443\u0445\u0430\u043d \u04af\u043b\u0433\u044d\u0440', 'adventure': '\u0410\u0434\u0430\u043b \u044f\u0432\u0434\u0430\u043b'}
WS_URL = 'wss://api.elevenlabs.io/v1/text-to-dialogue/stream-input'
VOICES = (
    ('F05', '2fbKY6oIoxb3VdrHU3nZ', 'Цээл залуу эмэгтэй', 'Дулаан, цэвэр, амьд өгүүлэгч'),
    ('F06', 'JLQth0TrZGNkkXDWlIiI', 'Цоглог залуу эмэгтэй', 'Адал явдал, баяр хөөр'),
    ('F08A', '4LKTcOtHialvLoPCZeeB', 'Зөөлөн эмэгтэй', 'Унтахын өмнөх үлгэр'),
    ('GRANDMA', '59c6G3Xy0Iatagtw2tVu', 'Эмээгийн үлгэр', 'Уужуу, тайван өнгө'),
    ('BILGUUN', 'KQhNCZcXa4AKEt3GoAdo', 'Залуу эрэгтэй', 'Тайван өгүүлэгч'),
    ('SOKOO', 'ZY2eShwTXxMs91i4OIqr', 'Адал явдлын өгүүлэгч', 'Амьд, эрэгтэй өгүүлэгч'),
)
ENTITLED = ('PAID', 'SANDBOX_PAID', 'PILOT_AUTHORIZED', 'REFUND_REQUESTED')
# Identical original, fictional audition text for all candidates; never a customer's book.
AUDITION = ('Эрт урьдын цагт, жижигхэн туулай ойд амьдардаг байжээ. '
            '[curious] Нэг өглөө тэр навчны цаанаас юу олсон гэж санана? '
            '[excited] Бяцхан шар эрвээхэй! '
            'Туулай инээмсэглээд гэртээ харьжээ.')


def audition_request(key=DEFAULT_VOICE, style=DEFAULT_STYLE):
    """Prepare only. Exactly one registered voice, fictional text, no credentials."""
    voice = next((v for v in VOICES if v[0] == key), None)
    if voice is None or style not in STYLE_TAGS:
        raise ValueError('Unknown narrator or reading style')
    spoken = STYLE_TAGS[style] + ' ' + AUDITION
    query = urlencode({'model_id': MODEL_ID, 'language_code': LANGUAGE_CODE,
                       'output_format': OUTPUT_FORMAT})
    return {'voice_id': voice[1], 'style': style, 'url': WS_URL+'?'+query,
            'frames': [{'voices': [voice[1]]},
                       {'inputs': [{'text': spoken, 'voice_id': voice[1]}]},
                       {'close_socket': True}],
            'estimated_input_characters': len(spoken),
            'generation_allowed': False, 'commercial_rights_verified': False}


def decode_frames(frames, *, max_bytes=2_000_000):
    """Decode received frames only; no socket or external call. Reject partial audio."""
    audio = bytearray()
    final = False
    for raw in frames:
        if final:
            raise ValueError('Unexpected frame after final')
        frame = json.loads(raw)
        if not isinstance(frame, dict) or frame.get('error') or frame.get('error_code') or frame.get('error_message'):
            raise ValueError('Provider error')
        if 'audio' in frame:
            chunk = frame['audio']
            if not isinstance(chunk, str) or len(chunk) > 4*((max_bytes-len(audio)+2)//3):
                raise ValueError('Audio size or format limit')
            audio.extend(base64.b64decode(chunk, validate=True))
            if len(audio)>max_bytes:
                raise ValueError('Audio size limit')
        final = frame.get('is_final') is True
    if not final or not audio:
        raise ValueError('Missing complete audio')
    return bytes(audio)


def controls(order, row):
    """Expose a non-generating selection mock only for entitled fictional fixtures."""
    p = order.get('personalization') or {}
    if not (order.get('state') == 'READY' and row.get('payment_state') in ENTITLED
            and order.get('mode') == 'DEMO_FIXTURE' and order.get('synthetic_only') is True
            and order.get('reference_kind') == 'description' and p.get('fictional') is True
            and p.get('mode') == 'description' and not p.get('source_asset_ids')):
        return ''
    options = ''.join(f'<option value="{key}"'+(' selected' if key == DEFAULT_VOICE else '')+
                      f'>{escape(label)} — {escape(note)}</option>'
                      for key, _, label, note in VOICES)
    styles = ''.join(f'<option value="{key}"'+(' selected' if key == DEFAULT_STYLE else '')+
                     f'>{escape(label)}</option>' for key,label in STYLE_LABELS.items())
    return ('<section id="elevenNarrators" aria-label="Дуут номын хоолойн сан" '
            'style="margin:18px auto;text-align:center;max-width:650px;line-height:1.6">'
            '<h3>Дуут ном · Eleven v4 Turbo</h3>'
            '<label>Үлгэр унших хоолой <select id="elevenVoice">'+options+'</select></label>'
            '<label> &middot; <select id="elevenStyle" aria-label="Reading style">'+styles+'</select></label>'
            '<p>Зургаан хоолойн туршилтын сонголт. Одоогоор сонголт хадгалахгүй, дуу үүсгэхгүй.</p>'
            '<button disabled>Хуудас сонсох</button> <button disabled>Бүтэн ном сонсох</button>'
            '<p>Монгол дуудлага, арилжааны эрх, кредит баталгаажсаны дараа идэвхжинэ.</p></section>')
