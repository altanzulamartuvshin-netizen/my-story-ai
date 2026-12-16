"""Build isolated Worker upload files from the existing catalog and flipbook template."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def build(output, *, order_sandbox=False):
    from pricing_catalog import public_catalog
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    data = {'catalog': public_catalog(),
            'fixture': json.loads((ROOT / 'cloud/fixture.json').read_text(encoding='utf-8')),
            'template': (ROOT / 'flipbook/template.html').read_text(encoding='utf-8')}
    if data['catalog']['checkout_enabled'] is not False or data['template'].count('__BOOK_DATA__') != 1:
        raise ValueError('Preview build blocked')
    if data['fixture'].get('origin') != 'MANUALLY_EDITED_SYNTHETIC':
        raise ValueError('Only synthetic preview is allowed')
    (output / 'preview-data.mjs').write_text('export default ' + json.dumps(data, ensure_ascii=True, separators=(',', ':')) + ';\n', encoding='utf-8')
    shutil.copyfile(ROOT / 'cloud/worker.mjs', output / 'worker.mjs')
    shutil.copyfile(ROOT / 'cloud/epub_guard.mjs', output / 'epub_guard.mjs')
    entry = 'sandbox_entry.mjs' if order_sandbox else 'entry.mjs'
    shutil.copyfile(ROOT / 'cloud' / entry, output / 'entry.mjs')
    if order_sandbox:
        for name in ('sandbox_book.mjs', 'order_queue.mjs', 'private_media.mjs', 'sandbox_intake.mjs', 'sandbox_audio.mjs', 'sandbox_audio_ui.mjs'):
            shutil.copyfile(ROOT / 'cloud' / name, output / name)
    subprocess.run(['node', str(ROOT / 'cloud/build_epub.mjs'), str(output.resolve())], check=True, timeout=30)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output')
    p.add_argument('--order-sandbox', action='store_true', help='Build the synthetic-only private order entry; no deployment')
    args = p.parse_args()
    build(args.output, order_sandbox=args.order_sandbox)

