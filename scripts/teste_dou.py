import urllib.request, json, re
H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36',
     'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8', 'Accept-Language': 'pt-BR,pt;q=0.9'}
def tenta(u, h=None, n=900):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=h or H), timeout=60); t = r.read().decode('utf-8', 'replace')
        print('OK', r.status, u, len(t)); print('   ', re.sub(r'\s+', ' ', t[:n])); return t
    except urllib.error.HTTPError as e: print('ERR', e.code, u, e.read()[:200])
    except Exception as e: print('EXC', u, e)
    print('-----', flush=True)
tenta('https://www.in.gov.br/leiturajornal?data=04-12-2026&secao=do1')
tenta('https://inlabs.in.gov.br/')
tenta('https://legis.senado.leg.br/dadosabertos/legislacao/lista.json?ano=2026&tipo=LEI', {'Accept':'application/json','User-Agent':'coisa-publica'}, 2500)
tenta('https://legis.senado.leg.br/dadosabertos/legislacao/lista.json?ano=2026&tipo=DEC', {'Accept':'application/json','User-Agent':'coisa-publica'}, 1500)
tenta('https://legis.senado.leg.br/dadosabertos/legislacao/lista.json?ano=2026&tipo=MPV', {'Accept':'application/json','User-Agent':'coisa-publica'}, 1500)
tenta('https://legis.senado.leg.br/dadosabertos/legislacao/tiposNorma.json', {'Accept':'application/json','User-Agent':'coisa-publica'}, 3000)
tenta('https://www4.planalto.gov.br/legislacao/portal-legis/legislacao-1/leis-ordinarias/2026-leis-ordinarias')
tenta('https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/lei/')
tenta('https://portal.stf.jus.br/servicos/dje/listarDiarioJustica.asp')
tenta('https://portal.stf.jus.br/processos/detalhe.asp?incidente=6779155')
tenta('https://www.normas.leg.br/api/public/normas?tipo=lei&ano=2026', {'Accept':'application/json','User-Agent':'coisa-publica'}, 1500)
