"""Read-only, hash-authorized intake for an existing AI book, never a generator."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import stat
import zipfile
import copy
from PIL import Image
from autonomous_storybook_v21 import safe_read, default_validate_image

IMAGE_KEYS = ('master', 'angle', 'cover', *(f'page{i:02d}' for i in range(1, 13)))
MAX_ARCHIVE = 100 * 1024 * 1024
MAX_IMAGE = 25 * 1024 * 1024


def digest(raw):return hashlib.sha256(raw).hexdigest()


def image_spec(checkpoint):
    if not isinstance(checkpoint, dict) or not isinstance(checkpoint.get('assets'), dict):
        raise ValueError('Checkpoint assets required')
    result = {}
    for key in IMAGE_KEYS:
        row = checkpoint['assets'].get(key)
        if (not isinstance(row, dict) or not isinstance(row.get('sha256'), str)
                or len(row['sha256']) != 64 or any(c not in '0123456789abcdef' for c in row['sha256'])
                or type(row.get('bytes')) is not int or not 0 < row['bytes'] <= MAX_IMAGE
                or not isinstance(row.get('file'), str) or Path(row['file']).name != row['file']
                or row['file'] in ('.', '..') or PureWindowsPath(row['file']).drive or '\\' in row['file']):
            raise ValueError('Malformed checkpoint image: ' + key)
        result[key] = row
    return result


def validate_bytes(raw, spec):
    if len(raw) != spec['bytes'] or digest(raw) != spec['sha256']:
        raise ValueError('Approved image hash/size mismatch')
    with Image.open(io.BytesIO(raw)) as image:
        width, height = image.size
        if min(width, height) < 64 or max(width, height) > 4096 or width * height > 18_000_000:
            raise ValueError('Image dimensions outside bounded policy')
    return default_validate_image(raw, expected_size=(width, height))


def intake_archive(archive, checkpoint, destination):
    """Extract only exact authorized images to fixed filenames; never overwrite."""
    archive, destination = Path(archive), Path(destination)
    specs = image_spec(checkpoint)
    if archive.stat().st_size > MAX_ARCHIVE:raise ValueError('Archive too large')
    source = safe_read(archive)
    before = digest(source)
    if before != checkpoint.get('archive_sha256'):
        raise ValueError('Approved archive hash mismatch')
    found = {}
    with zipfile.ZipFile(io.BytesIO(source)) as z:
        if len(z.infolist()) > 100:raise ValueError('Archive entry limit')
        for info in z.infolist():
            name = PurePosixPath(info.filename)
            if (name.is_absolute() or '..' in name.parts or '\\' in info.filename
                    or PureWindowsPath(info.filename).drive or stat.S_ISLNK(info.external_attr >> 16)):
                raise ValueError('Unsafe archive entry')
            if info.is_dir():continue
            keys = [key for key, spec in specs.items() if info.filename in (key + '.png', spec['file'])]
            if not keys:continue
            if len(keys) != 1 or keys[0] in found:raise ValueError('Duplicate approved image entry')
            key = keys[0]
            if info.file_size != specs[key]['bytes']:raise ValueError('Archive image size mismatch')
            raw = z.read(info)
            technical = validate_bytes(raw, specs[key])
            found[key] = (raw, technical, info.filename)
    if set(found) != set(IMAGE_KEYS):raise ValueError('Approved image set incomplete')
    if destination.is_symlink():raise ValueError('Symlink destination denied')
    destination.mkdir(parents=True, exist_ok=True)
    rows = {}
    # Validate all destination entries before writing any new image.
    for key, (raw, _, _) in found.items():
        path = destination / (key + '.png')
        if path.is_symlink() or (path.exists() and safe_read(path) != raw):
            raise ValueError('Existing destination differs; original preserved')
    for key, (raw, technical, member) in found.items():
        path = destination / (key + '.png')
        if not path.exists():
            with path.open('xb') as stream:stream.write(raw)
        rows[key] = {'file': path.name, 'source_member': member, 'sha256': specs[key]['sha256'],
                     'bytes': len(raw), 'dimensions': technical['size'], 'format': technical['format']}
    after = digest(safe_read(archive))
    if before != after:raise ValueError('Archive changed during intake')
    return {'status': 'VERIFIED', 'image_count': len(rows), 'archive_sha256': before,
            'archive_unchanged': True, 'images': rows, 'new_image_generations': 0}


def verify_directory(root, checkpoint):
    root = Path(root)
    if root.is_symlink():raise ValueError('Symlink image root denied')
    specs = image_spec(checkpoint)
    records = {}
    for key, spec in specs.items():
        path = root / (key + '.png')
        raw = safe_read(path)
        technical = validate_bytes(raw, spec)
        records[key] = {'file': path.name, 'sha256': spec['sha256'], 'bytes': len(raw),
                        'dimensions': technical['size'], 'format': technical['format']}
    return records


def reference_from_pdf(archive, checkpoint, template):
    """Copy the pinned PDF's story words into an unapproved experiment reference.

    This never recovers or migrates a production order plan/approval digest.
    PDF layout line wraps are joined; original PDF/manuscript bytes are untouched.
    """
    from pypdf import PdfReader
    if Path(archive).stat().st_size > MAX_ARCHIVE:raise ValueError('Archive too large')
    source = safe_read(Path(archive))
    if digest(source) != checkpoint['archive_sha256']:raise ValueError('Source archive changed')
    with zipfile.ZipFile(io.BytesIO(source)) as z:
        member = z.getinfo('book.pdf');spec = checkpoint['assets']['book']
        if member.file_size != spec['bytes'] or member.file_size > MAX_ARCHIVE:raise ValueError('Book PDF size mismatch')
        raw = z.read(member)
    if digest(raw) != spec['sha256']:raise ValueError('Original book PDF hash mismatch')
    reader = PdfReader(io.BytesIO(raw))
    if len(reader.pages) != 13:raise ValueError('Original book page count mismatch')
    texts, extracted_hashes = [], []
    for index, page in enumerate(reader.pages):
        extracted = page.extract_text()
        lines = extracted.splitlines()
        if (not lines or lines[0] != 'МИНИЙ ХҮҮХЭД — МИНИЙ ҮЛГЭР'
                or lines[-1].strip() != f'{index+1} / 13'):
            raise ValueError('Unexpected source PDF text layout')
        footer = [i for i, line in enumerate(lines) if line.startswith('MY STORY AI — ')]
        if len(footer) != 1 or footer[0] != len(lines) - 2:raise ValueError('Source PDF footer mismatch')
        body = ' '.join(lines[1:footer[0]])
        if not body or len(body) > (55 if index == 0 else 190):raise ValueError('Source text outside bounded contract')
        texts.append(body);extracted_hashes.append(digest(extracted.encode()))
    reference = copy.deepcopy(template)
    reference.pop('fixture_only', None)
    reference['reference_only'] = True
    matches = [text == old['text'] for text, old in zip(texts[1:], reference['plan']['pages'])]
    reference['plan']['title'] = texts[0]
    for page, text in zip(reference['plan']['pages'], texts[1:]):page['text'] = text
    reference['contract']['plan_sha256'] = digest(json.dumps(reference['plan'], sort_keys=True, ensure_ascii=False).encode())
    binding = {'source_pdf_sha256': spec['sha256'], 'source_pdf_pages': 13,
               'pdf_page_text_sha256': extracted_hashes, 'template_exact_text_matches': matches,
               'words_copied_from_pinned_pdf': True, 'original_order_plan_loaded': False,
               'reference_status': 'DRAFT_EXPERIMENT_ONLY; NOT_A_PRODUCTION_APPROVAL_DIGEST'}
    return reference, binding
