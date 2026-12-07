"""Package reviewed one/two-reference ComfyUI API exports without a model call."""
import argparse
import json
from pathlib import Path
from puzzle_library import local_studio_runtime as rt

def build(one, two, one_id, two_ids, out):
    graphs = {}
    for count, source, ids in [(1, one, [one_id]), (2, two, two_ids)]:
        source = Path(source)
        if not source.is_file() or source.is_symlink() or source.stat().st_size > 1_000_000:
            raise ValueError('Bounded local API export required')
        entry = {'graph': json.loads(source.read_bytes()), 'reference_order': ids}
        rt.graph_slots(entry, count)
        graphs[str(count)] = entry
    out = Path(out).resolve()
    raw = json.dumps({'version':1,'source_blob':rt.SOURCE_BLOB,'graphs':graphs}, indent=2).encode()
    with out.open('xb') as f:
        f.write(raw)
    return rt.identity(out)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--one',required=True)
    p.add_argument('--two',required=True)
    p.add_argument('--one-id',required=True)
    p.add_argument('--two-ids',nargs=2,required=True)
    p.add_argument('--out',required=True)
    a=p.parse_args()
    print(build(a.one,a.two,a.one_id,a.two_ids,a.out))
if __name__=='__main__':
    main()
