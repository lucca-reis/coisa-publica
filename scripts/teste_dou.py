import urllib.request, json, re
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={'Accept':'application/json','User-Agent':'coisa-publica'}), timeout=60)
    return r.read().decode('utf-8','replace')
B = 'https://legis.senado.leg.br/dadosabertos/legislacao/'
for u in ['44513958.json', 'LEI/2026/15564.json', 'lista.json?ano=2026&tipo=LCP', 'lista.json?ano=2026&tipo=EMC', 'lista.json?ano=2026&tipo=DLG', 'lista.json?ano=2026&tipo=DEC&mes=12', 'lista.json?dataInicio=20261201&dataFim=20261206', 'urn.json?urn=urn:lex:br:federal:lei:2026-12-03;15564']:
    try:
        t = get(B+u); print('OK', u, len(t)); print(t[:3000]); print('-----', flush=True)
        open('out/'+re.sub(r'\W','_',u)+'.json','w').write(t)
    except urllib.error.HTTPError as e: print('ERR', e.code, u, e.read()[:300])
    except Exception as e: print('EXC', u, e)
