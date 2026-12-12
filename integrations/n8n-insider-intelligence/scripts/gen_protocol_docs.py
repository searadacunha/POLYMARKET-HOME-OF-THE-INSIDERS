"""Regenerates protocol/polymarket_n8n_mission.schema.json, protocol/catalogue.json and CATALOGUE.md from pmi.ops.OPS (single source)."""
import json, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from pmi import protocol, ops
def ptxt(sch):
    props, req = sch.get('properties') or {}, set(sch.get('required') or [])
    if not props: return '—'
    out = []
    for k, v in props.items():
        t = 'enum ' + '/'.join(map(str, v['enum'])) if 'enum' in v else (v.get('type') if isinstance(v.get('type'), str) else '/'.join(v.get('type', [])))
        out.append((f'**{k}**' if k in req else k) + ':' + t)
    return ', '.join(out)
def main(check=False):
    files = {'protocol/polymarket_n8n_mission.schema.json': json.dumps(protocol.mission_schema(), ensure_ascii=False, indent=1),
             'protocol/catalogue.json': json.dumps(ops.catalogue(), ensure_ascii=False, indent=1)}
    md = (ROOT / 'CATALOGUE.md').read_text().split('| `system.status`')[0]
    md += '\n'.join(f"| `{n}` | POLYMARKET_{o['module']} | {ptxt(o['params'])} |" for n, o in ops.OPS.items()) + '\n'
    files['CATALOGUE.md'] = md
    diff = []
    for rel, txt in files.items():
        p = ROOT / rel
        if p.read_text() != txt:
            diff.append(rel)
            if not check: p.write_text(txt)
    print(('DIFF ' if check else 'written ') + str(diff))
if __name__ == '__main__': main('--check' in sys.argv)
