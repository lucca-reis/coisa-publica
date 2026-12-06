import urllib.request, json, re, collections, html
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 coisa-publica'}), timeout=60)
    return r.read().decode('utf-8', 'replace')
out = {}
for d, s in [('04-12-2026','do1'), ('04-12-2026','do1e'), ('01-12-2026','do1'), ('27-11-2026','do1')]:
    try:
        t = get(f'https://www.in.gov.br/leiturajornal?data={d}&secao={s}')
    except Exception as e:
        print('ERR', d, s, e); continue
    m = re.search(r'<script id="params" type="application/json">(.*?)</script>', t, re.S)
    print(d, s, len(t), bool(m), flush=True)
    if not m: print(t[:1500]); continue
    js = json.loads(m.group(1)); arr = js.get('jsonArray') or []
    print(' itens', len(arr), list(js)[:10])
    c = collections.Counter((a.get('hierarchyStr') or '').split('/')[0] for a in arr); print(' ', c.most_common(25))
    sel = [a for a in arr if re.match(r'(Presidência da República|Atos do Poder|Atos do Congresso|Congresso Nacional|Supremo Tribunal|Poder Judiciário|Câmara dos Deputados|Senado Federal)', a.get('hierarchyStr') or '')]
    for a in sel[:40]: print('  *', a.get('hierarchyStr'), '|', a.get('artType'), '|', a.get('title'), '|', (a.get('content') or '')[:220].replace('\n',' '))
    out[f'{d}-{s}'] = sel[:60]
    if arr: out['exemplo'] = arr[0]
# one full act
try:
    u = 'https://www.in.gov.br/en/web/dou/-/' + out['04-12-2026-do1'][0]['urlTitle']
    t = get(u); print('ATO', u, len(t))
    m = re.search(r'<div class="texto-dou">(.*?)</div>\s*</div>', t, re.S)
    print(re.sub(r'<[^>]+>', ' ', m.group(1))[:2000] if m else t[:1500])
except Exception as e: print('ERR ato', e)
json.dump(out, open('out/dou.json', 'w'), ensure_ascii=False, indent=1)
