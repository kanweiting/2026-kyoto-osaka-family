"""從 IG 匯出檔讀「珍藏」（saved_collections.json）裡某個收藏集的貼文：網址、文案、作者 → 分批檔給 Claude 抽地點

用法：python tools/importers/ig_saved_collection.py <IG 匯出 zip 或 saved_collections.json> "<收藏集名稱>" <輸出資料夾> [每批筆數=75]
      收藏集名稱寫 --all：改讀 saved_posts.json（全部「已儲存」），檔案路徑給 zip 或 saved_posts.json
      加 --kw "<正規式>"：命中關鍵字的貼文排在前面、並標 kw=true
  例：python tools/importers/ig_saved_collection.py _raw/exports/instagram-xxx.zip "KYOTO" _raw/ig
輸出：ig_saved_posts.json（全部）、ig_batch_*.json（分批），格式跟 EXTRACT_PROMPT.md 要的一樣（url, owner, caption, ts）
注意：Meta 匯出檔的中文是 UTF-8 被當 Latin-1 存的亂碼，這裡會還原；匯出檔含整個帳號的私人資料，請放在 _raw/，不要進 repo
"""
import datetime, json, os, sys, zipfile

src, NAME, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]
SIZE = int(sys.argv[4]) if len(sys.argv) > 4 else 75
fix = lambda s: s.encode('latin-1').decode('utf-8') if isinstance(s, str) else s
def unmojibake(x):
    if isinstance(x, str):
        try: return fix(x)
        except (UnicodeEncodeError, UnicodeDecodeError): return x
    if isinstance(x, list): return [unmojibake(i) for i in x]
    if isinstance(x, dict): return {unmojibake(k): unmojibake(v) for k, v in x.items()}
    return x
import re
KW = sys.argv[sys.argv.index('--kw') + 1] if '--kw' in sys.argv else None
ALL = NAME == '--all'
want = 'saved/saved_posts.json' if ALL else 'saved/saved_collections.json'
if src.endswith('.zip'):
    z = zipfile.ZipFile(src)
    raw = z.read(next(n for n in z.namelist() if n.endswith(want)))
else:
    raw = open(src, 'rb').read()
data = unmojibake(json.loads(raw))
cols = data[next(iter(data))] if isinstance(data, dict) else data

def fields(items):
    """把 [{label, value} | {dict:[...], title}] 攤平成 {label: value}；巢狀的 dict 依 title 收成 list"""
    out = {}
    for it in items:
        if 'label' in it: out[it['label']] = it.get('value', it.get('timestamp_value'))
        elif 'dict' in it: out.setdefault(it.get('title') or '_', []).append(it['dict'])
    return out

sys.stdout.reconfigure(encoding='utf-8')
names = []
posts = []
if ALL:                                     # saved_posts.json：每筆就是一則貼文
    for e in cols:
        g = fields(e.get('label_values', []))
        url = g.get('網址')
        if not url: continue
        owner = ''
        for o in g.get('擁有者', []):
            for oo in o:
                of = fields(oo.get('dict', []))
                owner = of.get('用戶名稱') or of.get('名稱') or owner
        posts.append(dict(url=url.split('?')[0], owner=owner, caption=g.get('說明文字', '') or '',
                          ts=datetime.datetime.fromtimestamp(e.get('timestamp') or 0).isoformat(timespec='minutes')))
    names = ['（全部已儲存）']
    cols = []
for c in cols:
    f = fields(c.get('label_values', []))
    nm = str(f.get('名稱', ''))
    names.append(nm)
    if nm.strip().lower() != NAME.strip().lower(): continue
    for group in f.get('_', []):
        for entry in group:
            g = fields(entry.get('dict', [])) if 'dict' in entry else {}
            url = g.get('網址')
            if not url: continue
            owner = ''
            for o in g.get('擁有者', []):
                for oo in o:
                    of = fields(oo.get('dict', []))
                    owner = of.get('用戶名稱') or of.get('名稱') or owner
            posts.append(dict(url=url.split('?')[0], owner=owner, caption=g.get('說明文字', '') or '',
                              ts=datetime.datetime.fromtimestamp(entry.get('timestamp') or c.get('timestamp') or 0).isoformat(timespec='minutes')))
if KW:
    for p in posts: p['kw'] = bool(re.search(KW, p['caption'] + ' ' + p['owner'], re.I))
    posts.sort(key=lambda p: not p['kw'])     # 命中關鍵字的先處理
if not posts:
    sys.exit(f'找不到收藏集「{NAME}」或裡面沒有貼文；匯出檔裡的收藏集：' + '、'.join(names))
os.makedirs(out_dir, exist_ok=True)
json.dump(posts, open(os.path.join(out_dir, 'ig_saved_posts.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for i in range(0, len(posts), SIZE):
    json.dump(posts[i:i + SIZE], open(os.path.join(out_dir, f'ig_batch_{i // SIZE + 1:02d}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
empty = sum(1 for p in posts if not p['caption'].strip())
print(f'收藏集：{"、".join(names)}')
print(f'「{NAME}」共 {len(posts)} 則（沒有文案 {empty} 則）→ {out_dir}，分 {-(-len(posts) // SIZE)} 批')
