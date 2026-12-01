"""找出 base_places 裡可能重複的地點（距離近＋名稱幾乎一樣），預設只列出；加 --apply 才合併

用法：python tools/dedupe_places.py [--apply] [--km 0.15] [--pair 保留名稱=刪除名稱 ...]
判斷：兩點距離 < km，且（正規化後名稱相同，或一方名稱是另一方去掉分店字尾／括號後的結果，或日文名相同）
合併：保留「資料比較多」的那筆（有推車資料、評論、連結多的），另一筆的 links／comments／lists／src 併進來後刪除
不合併：店家 vs 所在的商場（例如「大丸京都店」vs「大丸京都店裡的某家店」），因為名稱不會「幾乎一樣」
"""
import json, math, os, re, sys
sys.stdout.reconfigure(encoding='utf-8')
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'src', 'base_places.json')
KM = float(sys.argv[sys.argv.index('--km') + 1]) if '--km' in sys.argv else 0.15
B = json.load(open(P, encoding='utf-8'))
SUFFIX = r'(本店|本館|總店|総本店|店|京都店|大阪店|梅田店|難波店|なんば店|心斎橋店|心齋橋店|kyoto|osaka|umeda|namba|shinsaibashi|japan|日本)$'
def keyname(s):
    s = re.sub(r'[（(【\[].*?[)）】\]]', '', str(s or '')).lower()
    s = re.sub(r'[\s\W_・｜|]+', '', s)
    for _ in range(2): s = re.sub(SUFFIX, '', s)
    return s
def dist(a, b):
    r = math.pi / 180
    return 6371 * math.hypot((b['lng'] - a['lng']) * r * math.cos((a['lat'] + b['lat']) / 2 * r), (b['lat'] - a['lat']) * r)
def score(p):
    return (bool((p.get('access') or {}).get('stroller')) * 5 + len(p.get('comments') or []) + len(p.get('links') or []) +
            (2 if not p['id'].startswith(('w_ig_', 'w_th_', 'w_social')) else 0))
pairs = []
for i, a in enumerate(B):
    if not a.get('lat'): continue
    ka, ja = keyname(a['name']), keyname(a.get('name_ja'))
    for b in B[i + 1:]:
        if not b.get('lat') or dist(a, b) >= KM: continue
        kb, jb = keyname(b['name']), keyname(b.get('name_ja'))
        same = (len(ka) >= 2 and ka == kb) or (len(ja) >= 2 and ja in (jb, kb)) or (len(jb) >= 2 and jb == ka)
        if same: pairs.append((a, b))
byname = {p['name']: p for p in B}
for arg in sys.argv:
    if arg.startswith('--pair='):
        k, d = arg[7:].split('=', 1)
        if k in byname and d in byname: pairs.append((byname[k], byname[d]))
for a, b in pairs:
    print(f"{round(dist(a, b) * 1000) if a.get('lat') and b.get('lat') else -1:4d}m | {a['id']:14} {a['name'][:28]:28} ↔ {b['id']:14} {b['name'][:28]}")
print(f'可能重複：{len(pairs)} 組')
if '--apply' in sys.argv:
    gone = set()
    for a, b in pairs:
        if a['id'] in gone or b['id'] in gone: continue
        forced = any(x is a and y is b for x, y in pairs[len(pairs) - sum(1 for g in sys.argv if g.startswith('--pair=')):])
        keep, drop = (a, b) if forced or score(a) >= score(b) else (b, a)
        for f in ['links', 'comments', 'lists', 'src', 'ig', 'threads']:
            for v in drop.get(f) or []:
                if v not in keep.setdefault(f, []): keep[f].append(v)
        if not keep.get('note') and drop.get('note'): keep['note'] = drop['note']
        for n in [drop['name'], drop.get('name_ja')] + (drop.get('aliases') or []):   # 被合併的名字記成別名，之後匯入才認得
            if n and n != keep['name'] and n not in keep.setdefault('aliases', []): keep['aliases'].append(n)
        gone.add(drop['id'])
    B = [p for p in B if p['id'] not in gone]
    json.dump(B, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(f'已合併 {len(gone)} 筆，剩 {len(B)} 個地點')
