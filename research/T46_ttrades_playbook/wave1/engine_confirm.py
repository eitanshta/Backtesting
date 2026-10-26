"""Engine confirmation: booked == base minus flagged trade by trade; phantoms == flagged set.
  python engine_confirm.py <base csv> <flag csv> <engine trades csv> <engine phantoms csv> <out json>"""
import csv, json, sys, subprocess
sys.path.insert(0, '.'); sys.path.insert(0, '../../..')
from score import load, flag_of
b, fl, et, ep, out = sys.argv[1:6]
B = load(b); f = flag_of(B, fl); E = load(et); P = list(csv.DictReader(open(ep)))
kb = [(x['fill'], x['side'], x['net']) for x, g in zip(B, f) if not g]; ke = [(x['fill'], x['side'], x['net']) for x in E]
fs = {(x['fill'], x['side']) for x, g in zip(B, f) if g}; ps = {(p['fill_dt'], p['side']) for p in P}
diff = subprocess.run(['git', 'diff', '--stat', 'dbf0872', 'HEAD', '--', 'src', 'scripts', 'config'], capture_output=True, text=True, cwd='../../..').stdout.strip()
dirty = subprocess.run(['git', 'status', '--porcelain', '--untracked-files=no'], capture_output=True, text=True, cwd='../../..').stdout.strip()
r = dict(booked_n=len(E), booked_net=round(sum(x['net'] for x in E), 2), booked_equals_base_minus_flagged=kb == ke,
         phantom_n=len(P), phantom_net=round(sum(float(p['net_rr']) for p in P), 2), phantoms_equal_flagged=ps == fs,
         rescore_flag_n=int(f.sum()), rescore_flag_net=round(sum(x['net'] for x, g in zip(B, f) if g), 2),
         engine_code_diff_vs_dbf0872=diff or 'empty', tracked_dirty=dirty)
print(r); json.dump(r, open(out, 'w'), indent=1)
