"""把 subagent 從 IG／Threads 抽出的地點（*_places_*.json，格式見 _raw/ig/EXTRACT_KANSAI.md）整理成 research_places.py 吃的格式

用法：python tools/importers/social_places.py <輸出.json> <清單名稱> <places 檔 glob> [<清單名稱> <glob> ...]
  例：python tools/importers/social_places.py _raw/social_research.json "IG 已儲存" "_raw/ig/ig_places_*.json" "Threads 按讚" "_raw/threads/threads_places_*.json"
- 同名（正規化後）的地點合併成一筆：來源連結最多 4 個、評論句最多 3 句
- 之後跑：SHEET_API=<exec 網址> python tools/importers/research_places.py <輸出.json>
"""
import glob, json, re, sys
sys.stdout.reconfigure(encoding='utf-8')
out_path, args = sys.argv[1], sys.argv[2:]
norm = lambda s: re.sub(r'[\s\W_]+', '', re.sub(r'[（(].*?[)）]', '', str(s or ''))).lower()
CITY_JA = {'京都': '京都', '大阪': '大阪', '奈良': '奈良', '神戶': '神戸', '兵庫其他': '兵庫', '和歌山': '和歌山', '滋賀': '滋賀'}
merged = {}; n_posts = n_hits = 0
for label, pat in zip(args[0::2], args[1::2]):
    for f in sorted(glob.glob(pat)):
        for post in json.load(open(f, encoding='utf-8')):
            n_posts += 1
            ps = post.get('places') or []
            if ps: n_hits += 1
            who = post.get('owner') or post.get('author') or ''
            for q in ps:
                name = (q.get('name') or '').strip()
                if not name: continue
                k = norm(q.get('name_ja')) or norm(name)
                m = merged.get(k) or merged.get(norm(name))
                if not m:
                    city = q.get('city') or ''
                    m = merged[k] = dict(name=name, name_ja=q.get('name_ja') or '', type=q.get('type') or '其他', subcat=q.get('subcat') or '',
                        address=q.get('address') or None, geo_hint=CITY_JA.get(city, ''), lat=None, lng=None, indoor=None, stroller=None, nursing=None,
                        closed='', december=None, note=q.get('note') or '', facts=[], sources=[], lists=[])
                if label not in m['lists']: m['lists'].append(label)
                src = dict(name=f'{label}：@{who}' if who else label, url=post.get('url'))
                if src['url'] and all(s['url'] != src['url'] for s in m['sources']) and len(m['sources']) < 4: m['sources'].append(src)
                qt = (q.get('quote') or '').strip()
                if qt and qt not in m['facts'] and len(m['facts']) < 3: m['facts'].append(qt[:120])
                if not m['note'] and q.get('note'): m['note'] = q['note']
                if not m['address'] and q.get('address'): m['address'] = q['address']
json.dump({'places': list(merged.values())}, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'貼文 {n_posts} 則、有關西地點的 {n_hits} 則 → 不重複地點 {len(merged)} 個 → {out_path}')
