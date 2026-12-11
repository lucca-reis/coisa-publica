import urllib.request, json, datetime
def get(u):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'Accept':'application/json','User-Agent':'coisa-publica'}), timeout=60).read())
    except Exception as e: return {'erro': str(e)}
h = datetime.date.today().isoformat(); d0 = (datetime.date.today()-datetime.timedelta(days=4)).isoformat()
A='https://dadosabertos.camara.leg.br/api/v2/'
for q in [f'votacoes?dataInicio={d0}&dataFim={h}&idOrgao=180&itens=200&ordem=DESC&ordenarPor=dataHoraRegistro',
          f'votacoes?dataInicio={d0}&dataFim={h}&itens=200&ordem=DESC&ordenarPor=dataHoraRegistro',
          f'votacoes?dataInicio={d0}&itens=50', f'votacoes?itens=20&ordem=DESC&ordenarPor=dataHoraRegistro',
          f'orgaos/180/votacoes?dataInicio={d0}&dataFim={h}&itens=50&ordem=DESC&ordenarPor=dataHoraRegistro',
          f'proposicoes?siglaTipo=PEC&ano=2026&itens=100&ordem=DESC&ordenarPor=id']:
    r = get(A+q); ds = r.get('dados') if isinstance(r, dict) else None
    print('==', q, r.get('erro') if 'erro' in r else len(ds or []))
    for x in (ds or [])[:8]: print('  ', json.dumps(x, ensure_ascii=False)[:300])
