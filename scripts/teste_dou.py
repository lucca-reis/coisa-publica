import urllib.request, json
A='https://dadosabertos.camara.leg.br/api/v2/'
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(A+u, headers={'Accept':'application/json'}), timeout=60).read())
for vid in ['2662639-116','2662639-100','2662639-98']:
    print(json.dumps(get('votacoes/'+vid)['dados'], ensure_ascii=False)[:1800])
print(json.dumps(get('votacoes?dataInicio=2026-12-10&dataFim=2026-12-11&idOrgao=180&itens=3')['dados'], ensure_ascii=False)[:1500])
