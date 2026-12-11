import urllib.request, json, datetime
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'Accept':'application/json','User-Agent':'coisa-publica'}), timeout=60).read())
h = datetime.date.today().isoformat()
ev = get(f'https://dadosabertos.camara.leg.br/api/v2/eventos?dataInicio={h}&dataFim={h}&itens=100')['dados']
for e in ev:
    if any(o.get('sigla')=='PLEN' for o in e.get('orgaos',[])):
        print(e['id'], e['situacao'], e['descricao'][:80])
        pa = get(f"https://dadosabertos.camara.leg.br/api/v2/eventos/{e['id']}/pauta")['dados']
        print(json.dumps(pa[:2], ensure_ascii=False)[:2500])
v = get(f'https://dadosabertos.camara.leg.br/api/v2/votacoes?dataInicio={h}&dataFim={h}&idOrgao=180&itens=5&ordem=DESC&ordenarPor=dataHoraRegistro')['dados']
print(json.dumps(v[:2], ensure_ascii=False)[:1500])
if v: print(json.dumps(get(f"https://dadosabertos.camara.leg.br/api/v2/votacoes/{v[0]['id']}")['dados'], ensure_ascii=False)[:2500])
s = get(f"https://legis.senado.leg.br/dadosabertos/plenario/agenda/dia/{h.replace('-','')}.json"); print(json.dumps(s, ensure_ascii=False)[:1500])
