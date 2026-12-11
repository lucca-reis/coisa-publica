"""Cartões automáticos: tudo o que foi tratado no mandato atual dos Três Poderes.

O mandato atual começa em 1º de janeiro do ano da posse do presidente (2023, 2027, 2031…; a partir de 2027 a posse é em 5 de janeiro)
e vale também para a legislatura do Congresso, que começa em 1º de fevereiro do mesmo ano. Entra no arquivo:
  1. Toda proposição (PL, PLP, PEC, MPV, PDL) votada no Plenário da Câmara desde o início do mandato.
  2. Toda medida provisória editada e toda proposta enviada pelo Poder Executivo desde o início do mandato.
  3. Toda proposição que virou norma jurídica desde o início do mandato.
  4. Toda matéria votada no Plenário do Senado (votação nominal) desde o início do mandato.
O Supremo não tem dados abertos parecidos; os cartões do STF continuam escritos à mão em index.html.

Fontes (dados abertos):
  Câmara  https://dadosabertos.camara.leg.br/arquivos/  votacoes, votacoesObjetos, votacoesProposicoes, proposicoes, proposicoesAutores (CSV anuais)
          https://dadosabertos.camara.leg.br/api/v2/proposicoes/{id}  para proposições de anos não baixados
  Senado  https://legis.senado.leg.br/dadosabertos/votacao?dataInicio=&dataFim=  e  /processo?sigla=&numero=&ano=
Grava data/projetos.json (os cartões, no mesmo formato de PROJECTS no index.html) e data/projetos-amostra.json
(cabeçalhos e exemplos das respostas, para conferir o formato). Só usa a biblioteca padrão."""
import csv, io, json, re, sys, time, datetime, zoneinfo, pathlib, unicodedata, urllib.request, urllib.parse

csv.field_size_limit(10**8)
BR = zoneinfo.ZoneInfo('America/Sao_Paulo')
HOJE = datetime.datetime.now(BR).date()
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'data'
ARQ = 'https://dadosabertos.camara.leg.br/arquivos/'
API = 'https://dadosabertos.camara.leg.br/api/v2/'
SEN = 'https://legis.senado.leg.br/dadosabertos/'
UA = {'User-Agent': 'coisa-publica (coisapublica.io)', 'Accept': 'application/json'}
TIPOS = {'PL', 'PLP', 'PEC', 'MPV', 'PDL'}
NOME_TIPO = {'PL': 'Projeto de Lei', 'PLP': 'Projeto de Lei Complementar', 'PEC': 'Proposta de Emenda à Constituição',
             'MPV': 'Medida Provisória', 'PDL': 'Projeto de Decreto Legislativo'}
SIGLA_SEN = {'PLS': 'PL', 'PLC': 'PL', 'PDS': 'PDL', 'PDC': 'PDL', 'MPV': 'MPV', 'PEC': 'PEC', 'PL': 'PL', 'PLP': 'PLP', 'PDL': 'PDL', 'PLN': 'PL'}
log, amostra = [], {}

# ---------- início do mandato ----------
ano0 = 2023 + 4 * ((HOJE.year - 2023) // 4)
if HOJE < datetime.date(ano0, 1, 1): ano0 -= 4
INICIO = datetime.date(ano0, 1, 1).isoformat()
INICIO_LEG = datetime.date(ano0, 2, 1).isoformat()
FIM = HOJE.isoformat()

def baixar(url, tentativas=3):
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                return r.read().decode('utf-8-sig', 'replace')
        except Exception as ex:
            if i == tentativas - 1: raise
            time.sleep(5 * (i + 1))

def get(url, chave=None):
    try:
        time.sleep(0.25)
        js = json.loads(baixar(url, 2) or 'null')
        if chave and chave not in amostra: amostra[chave] = {'url': url, 'resposta': js[:3] if isinstance(js, list) else js}
        return js
    except Exception as ex:
        log.append(f'{url}: {ex}'); return None

def tabela(nome, ano):
    """Linhas de um CSV anual da Câmara (lista vazia se não existir)."""
    url = f'{ARQ}{nome}/csv/{nome}-{ano}.csv'
    try:
        linhas = list(csv.DictReader(io.StringIO(baixar(url)), delimiter=';'))
    except Exception as ex:
        log.append(f'{nome} {ano}: {ex}'); return []
    if f'{nome}-cab' not in amostra and linhas: amostra[f'{nome}-cab'] = {'url': url, 'colunas': list(linhas[0].keys()), 'exemplo': linhas[0]}
    return linhas

def col(r, *nomes):
    for n in nomes:
        if n in r and r[n] not in (None, ''): return str(r[n]).strip()
    return ''

def norm(t):
    t = unicodedata.normalize('NFD', str(t or ''))
    return re.sub(r'\s+', ' ', ''.join(c for c in t if not unicodedata.combining(c))).upper().strip()

def achar(o, *nomes):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in nomes and v not in (None, ''): return v
        for v in o.values():
            r = achar(v, *nomes)
            if r not in (None, ''): return r
    elif isinstance(o, list):
        for v in o:
            r = achar(v, *nomes)
            if r not in (None, ''): return r
    return None

def listas(o, chave):
    out = []
    if isinstance(o, list):
        if o and isinstance(o[0], dict) and chave in o[0]: out.append(o)
        for v in o: out += listas(v, chave)
    elif isinstance(o, dict):
        for v in o.values(): out += listas(v, chave)
    return out

def itens(o, chave):
    """Todos os dicionários que têm a chave, em qualquer nível (a base do Senado devolve um objeto sozinho em vez de lista quando há um só)."""
    out = []
    if isinstance(o, dict):
        if chave in o: out.append(o)
        for v in o.values(): out += itens(v, chave)
    elif isinstance(o, list):
        for v in o: out += itens(v, chave)
    return out

def br(iso):
    return f'{iso[8:10]}/{iso[5:7]}/{iso[:4]}' if len(iso) >= 10 else iso

# ---------- título curto a partir da ementa ----------
def valor(v):
    try: n = float(v.replace('.', '').replace(',', '.'))
    except ValueError: return 'R$ ' + v
    for lim, nome in ((1e9, 'bilhão', ), (1e6, 'milhão'), (1e3, 'mil')):
        if n >= lim:
            q = n / lim; t = (f'{q:.1f}'.rstrip('0').rstrip('.')).replace('.', ',')
            if nome == 'mil': return f'R$ {t} mil'
            return f'R$ {t} {nome if q < 2 else nome.replace("ão", "ões")}'
    return f'R$ {v}'

def titulo(ementa, sigla):
    e = re.sub(r'\s+', ' ', ementa or '').strip()
    if not e: return ''
    if re.match(r'^Abre\b.*cr[ée]dito (extraordin|especial|suplementar)', e, re.I):
        k = re.search(r'cr[ée]dito (extraordinário|especial|suplementar)', e, re.I).group(1).lower()
        q = re.search(r'em favor d([aoe]s?) (.+?)(?:,| no valor| e d[aeo]s? )', e, re.I)
        v = re.search(r'valor (?:global )?de R\$ ?([\d.,]*\d)', e, re.I)
        art = {'o': 'o ', 'a': 'a ', 'os': 'os ', 'as': 'as ', 'e': ''}.get(q.group(1).lower(), '') if q else ''
        quem = (' para ' + art + q.group(2).strip()) if q else ''
        return f'Crédito {"extra" if k == "extraordinário" else k}{" de " + valor(v.group(1)) if v else ""}{quem}'
    m = re.match(r'^(Altera|Acrescenta|Modifica|Revoga|Dá nova redação|Inclui|Insere)\b.*?\bpara\s+(.+)$', e, re.I)
    if m and len(m.group(2)) > 15 and not re.match(r'^\S+-(l[ao]s?|se|lhes?)\b', m.group(2)): e = m.group(2)
    else:
        m = re.match(r'^Disp(õe|oe) sobre\s+(.+)$', e, re.I)
        if m: e = m.group(2)
    e = re.split(r', e dá outras? providências?', e)[0]
    # corta na primeira frase, sem cortar em abreviações (art., arts., nº, inc., Ltda.)
    m = re.search(r'(?<!\bart)(?<!\barts)(?<!\binc)(?<!\bLtda)(?<!\bn)(?<!\bS\.A)(?<!\b[A-Z])(\.\s|\.$|;)', e)
    if m: e = e[:m.start()]
    e = e.strip().rstrip('.').strip()
    e = e[0].upper() + e[1:] if e else e
    if len(e) > 110:
        e = e[:110].rsplit(' ', 1)[0].rstrip(',;:') + '…'
    return e

# ---------- normas (Diário Oficial) ----------
NORMA_TIPO = {  # sigla na base do Senado -> (prefixo do slug, nome, código, poder)
    'LEI': ('lei', 'Lei', 'Lei', 'exec'), 'LCP': ('lcp', 'Lei Complementar', 'Lei Complementar', 'exec'),
    'EMC': ('ec', 'Emenda Constitucional', 'EC', 'senado'), 'MPV': ('mpv', 'Medida Provisória', 'MP', 'exec'),
    'DEC': ('dec', 'Decreto', 'Decreto', 'exec'), 'DLG': ('dlg', 'Decreto Legislativo', 'Decreto Legislativo', 'senado'),
    'ADI': ('adi', 'Ação Direta de Inconstitucionalidade', 'ADI', 'stf'), 'ADPF': ('adpf', 'Arguição de Descumprimento de Preceito Fundamental', 'ADPF', 'stf'),
    'ADCon': ('adc', 'Ação Declaratória de Constitucionalidade', 'ADC', 'stf'), 'ADO': ('ado', 'Ação Direta de Inconstitucionalidade por Omissão', 'ADO', 'stf')}
def norma_de(txt):
    t = norm(txt)
    m = re.search(r'(LEI COMPLEMENTAR|LEI ORDINARIA|LEI|EMENDA CONSTITUCIONAL|DECRETO LEGISLATIVO)\s*(?:N[O.º°]*\s*)?(\d[\d.]*)\s*(?:/\s*(\d{4})|,?\s*DE\s+[^/]{0,30}?(\d{4}))', t)
    if not m: return None
    pre = {'LEI COMPLEMENTAR': 'lcp', 'EMENDA CONSTITUCIONAL': 'ec', 'DECRETO LEGISLATIVO': 'dlg'}.get(m.group(1), 'lei')
    return f'{pre}-{int(m.group(2).replace(".", ""))}-{m.group(3) or m.group(4)}'
def milhar(n): return f'{int(n):,}'.replace(',', '.')
def iso(d): return '-'.join(reversed(str(d or '').split('/'))) if re.match(r'\d{2}/\d{2}/\d{4}$', str(d or '')) else ''

# situação da Câmara em palavras simples
SIT = [(r'TRANSFORMAD[OA] EM NORMA', 'Virou norma jurídica'), (r'TRANSFORMADO NA LEI', 'Virou lei'), (r'AGUARDANDO SANCAO', 'Aguarda sanção do presidente'),
       (r'AGUARDANDO PROMULGACAO', 'Aguarda promulgação'), (r'APRECIACAO PELO SENADO', 'Aprovado na Câmara; aguarda o Senado'),
       (r'REMETIDA AO SENADO|ENVIADA AO SENADO', 'Aprovado na Câmara; enviado ao Senado'), (r'ARQUIVAD', 'Arquivado'),
       (r'PERDEU A EFICACIA|PERDA DE EFICACIA|VIGENCIA ENCERRADA|PRAZO DE VIGENCIA', 'MP perdeu a validade'),
       (r'PRONTA PARA PAUTA NO PLENARIO|PRONTA PARA PAUTA EM PLENARIO', 'Pronto para votação no Plenário da Câmara'),
       (r'AGUARDANDO DELIBERACAO DE RECURSO', 'Aguarda recurso na Câmara'), (r'AGUARDANDO PARECER', 'Aguarda parecer em comissão da Câmara'),
       (r'AGUARDANDO DESIGNACAO DE RELATOR', 'Aguarda relator em comissão da Câmara'), (r'TRAMITANDO EM CONJUNTO', 'Tramita junto com outra proposta na Câmara'),
       (r'AGUARDANDO DESPACHO', 'Aguardando despacho na Câmara'), (r'AGUARDANDO VOTACAO', 'Aguarda votação na Câmara'),
       (r'RETIRAD[OA] PELO AUTOR', 'Retirado pelo autor'), (r'DEVOLVID', 'Devolvido ao autor'), (r'VETAD|VETO TOTAL', 'Vetado'),
       (r'AGUARDANDO APRECIACAO|AGUARDANDO DELIBERACAO|EM TRAMITACAO', 'Em tramitação na Câmara')]
def capfix(t):
    for a, b in [('câmara dos deputados', 'Câmara dos Deputados'), ('senado federal', 'Senado Federal'), ('congresso nacional', 'Congresso Nacional'),
                 ('presidente da república', 'presidente da República'), ('senado', 'Senado'), ('câmara', 'Câmara')]:
        t = re.sub(r'\b' + a + r'\b', b, t)
    return t
def frase(t):
    t = (t or '').strip()
    return capfix(t[:1].upper() + t[1:].lower()) if t else ''
def situacao(t):
    n = norm(t)
    for re_, txt in SIT:
        if re.search(re_, n): return txt
    return frase(t) or 'Não informado'

# ---------- votações do Plenário da Câmara ----------
IMPORTANTE = re.compile(r'(APROVAD[OA]|REJEITAD[OA]).{0,40}(PROPOSTA|PROJETO|MEDIDA PROVISORIA|SUBSTITUTIVO|PARECER|REDACAO FINAL|EMENDA AGLUTINATIVA|PRIMEIRO TURNO|SEGUNDO TURNO|URGENCIA)'
                        r'|EM (PRIMEIRO|SEGUNDO) TURNO')
FORA = re.compile(r'DESTAQUE|MANTIDO O TEXTO|REQUERIMENTO DE (RETIRADA|ADIAMENTO|ENCERRAMENTO|VOTACAO POR PARTES|QUEBRA)|PRORROGACAO|EMENDA N|EMENDAS? DE PLENARIO|EMENDAS? DO SENADO N|SUPRESSIV|ADITIV|MODIFICATIV|ENCERRAMENTO DA DISCUSSAO|PREFERENCIA')
def peso(desc):
    n = norm(desc)
    if FORA.search(n) and not re.search(r'PRIMEIRO TURNO|SEGUNDO TURNO|SUBSTITUTIVO|RESSALVAD', n): return 0
    if not IMPORTANTE.search(n): return 0
    if re.search(r'URGENCIA', n): return 1
    if re.search(r'REDACAO FINAL|PARECER', n): return 2
    return 3
def placar(v):
    sim, nao = int(v['sim'] or 0), int(v['nao'] or 0)
    m = re.search(r'SIM:\s*(\d+)\D+NAO:\s*(\d+)', norm(v['desc']))
    if not (sim or nao) and m: sim, nao = int(m.group(1)), int(m.group(2))
    return sim, nao

anos_leg = list(range(ano0, HOJE.year + 1))
votacoes = {}
for ano in anos_leg:
    for r in tabela('votacoes', ano):
        if col(r, 'siglaOrgao') != 'PLEN': continue
        d = col(r, 'data')[:10]
        if not (INICIO_LEG <= d <= FIM): continue
        votacoes[col(r, 'id')] = {'d': d, 'h': col(r, 'dataHoraRegistro')[11:16], 'desc': col(r, 'descricao'),
                                  'ap': col(r, 'aprovacao'), 'sim': col(r, 'votosSim'), 'nao': col(r, 'votosNao')}
alvo = {}   # id da proposição → lista de votações
def liga(pid, sigla, vid):
    if sigla not in TIPOS or not pid or vid not in votacoes: return
    lst = alvo.setdefault(pid, [])
    if vid not in lst: lst.append(vid)
for ano in anos_leg:
    for nome in ('votacoesObjetos', 'votacoesProposicoes'):
        for r in tabela(nome, ano):
            liga(col(r, 'proposicao_id', 'idProposicao'), col(r, 'proposicao_siglaTipo', 'siglaTipo'), col(r, 'idVotacao', 'id'))
# os arquivos anuais só são atualizados uma vez por dia: as votações dos últimos dias vêm também da API, que é quase em
# tempo real (a votação de ontem à noite ou de hoje de manhã entra na rodada seguinte)
d0 = (HOJE - datetime.timedelta(days=4)).isoformat()
# (dataFim exclui o próprio dia: vai até amanhã; no máximo 100 por página)
d1 = (HOJE + datetime.timedelta(days=1)).isoformat()
recentes_api = []
for pag in range(1, 5):
    lst = get(f'{API}votacoes?' + urllib.parse.urlencode({'dataInicio': d0, 'dataFim': d1, 'idOrgao': 180, 'itens': 100, 'pagina': pag,
                                                            'ordem': 'DESC', 'ordenarPor': 'dataHoraRegistro'}), 'camara-votacoes-api')
    ds = (lst or {}).get('dados') or []
    recentes_api += ds
    if len(ds) < 100: break
novas = 0
for v in recentes_api:
    vid = str(v.get('id') or '')
    if not vid: continue
    det = (get(f'{API}votacoes/{vid}', 'camara-votacao-api') or {}).get('dados') or {}
    desc = det.get('descricao') or v.get('descricao') or ''
    # já no arquivo anual: só liga às proposições (os arquivos de ligação às vezes chegam depois)
    if vid in votacoes:
        for x in (det.get('proposicoesAfetadas') or []) + ([det['proposicaoObjeto']] if isinstance(det.get('proposicaoObjeto'), dict) else []):
            liga(str(x.get('id') or ''), x.get('siglaTipo') or '', vid)
        if v.get('proposicaoObjeto') and v.get('uriProposicaoObjeto'):
            liga(v['uriProposicaoObjeto'].rstrip('/').split('/')[-1], (v.get('proposicaoObjeto') or '').split(' ')[0], vid)
        continue
    votacoes[vid] = {'d': (v.get('data') or det.get('data') or '')[:10], 'h': (v.get('dataHoraRegistro') or '')[11:16], 'desc': desc,
                     'ap': str(v.get('aprovacao', '')), 'sim': '', 'nao': ''}
    for x in (det.get('proposicoesAfetadas') or []) + ([det['proposicaoObjeto']] if isinstance(det.get('proposicaoObjeto'), dict) else []):
        liga(str(x.get('id') or ''), x.get('siglaTipo') or '', vid)
    if v.get('proposicaoObjeto') and v.get('uriProposicaoObjeto'):
        liga(v['uriProposicaoObjeto'].rstrip('/').split('/')[-1], (v.get('proposicaoObjeto') or '').split(' ')[0], vid)
    # sem os números na descrição, conta os votos nominais
    if peso(desc) >= 2 and not any(placar(votacoes[vid])):
        vts = (get(f'{API}votacoes/{vid}/votos', 'camara-votos-api') or {}).get('dados') or []
        if vts:
            votacoes[vid]['sim'] = str(sum(1 for x in vts if norm(x.get('tipoVoto', '')) == 'SIM'))
            votacoes[vid]['nao'] = str(sum(1 for x in vts if norm(x.get('tipoVoto', '')) == 'NAO'))
    novas += 1
print(f'Câmara: {novas} votações recentes da API', flush=True)
print(f'Câmara: {len(votacoes)} votações no Plenário, {len(alvo)} proposições votadas', flush=True)

# ---------- proposições (anos do mandato e anteriores, quando votadas agora) ----------
props, autores = {}, {}
def guarda(r):
    pid = col(r, 'id')
    props[pid] = {'id': pid, 's': col(r, 'siglaTipo'), 'n': col(r, 'numero'), 'a': col(r, 'ano'), 'e': col(r, 'ementa'),
                  'ap': col(r, 'dataApresentacao')[:10], 'st': col(r, 'ultimoStatus_descricaoSituacao', 'statusProposicao_descricaoSituacao'),
                  'std': col(r, 'ultimoStatus_dataHora', 'statusProposicao_dataHora')[:10],
                  'tram': col(r, 'ultimoStatus_descricaoTramitacao', 'statusProposicao_descricaoTramitacao'),
                  'desp': col(r, 'ultimoStatus_despacho', 'statusProposicao_despacho'),
                  'teor': col(r, 'urlInteiroTeor')}
for ano in range(HOJE.year, 2002, -1):
    precisa = ano >= ano0
    linhas = tabela('proposicoes', ano)
    for r in linhas:
        s, pid = col(r, 'siglaTipo'), col(r, 'id')
        if s not in TIPOS: continue
        std = col(r, 'ultimoStatus_dataHora', 'statusProposicao_dataHora')[:10]
        norma = 'NORMA JURIDICA' in norm(col(r, 'ultimoStatus_descricaoSituacao', 'statusProposicao_descricaoSituacao')) and std >= INICIO
        if pid in alvo or norma or (precisa and s == 'MPV'): guarda(r)
        if norma: alvo.setdefault(pid, [])
    # autores: só dos anos que têm proposições guardadas
    if any(p['a'] == str(ano) for p in props.values()) or precisa:
        for r in tabela('proposicoesAutores', ano):
            pid = col(r, 'idProposicao')
            if precisa and pid not in props:
                # propostas do Poder Executivo apresentadas no mandato
                if norm(col(r, 'nomeAutor')) == 'PODER EXECUTIVO' and col(r, 'siglaTipo', 'proposicao_siglaTipo') in TIPOS | {''}:
                    autores.setdefault(pid, []).append(r)
                continue
            if pid in props: autores.setdefault(pid, []).append(r)
    del linhas
# propostas do Executivo do mandato que não estavam guardadas: lê de novo os anos do mandato
faltam = {pid for pid, rs in autores.items() if pid not in props and any(norm(col(x, 'nomeAutor')) == 'PODER EXECUTIVO' for x in rs)}
if faltam:
    for ano in anos_leg:
        for r in tabela('proposicoes', ano):
            if col(r, 'id') in faltam and col(r, 'siglaTipo') in TIPOS: guarda(r)
# votadas no mandato mas apresentadas antes de 2003: API
for pid in [p for p in alvo if p not in props][:300]:
    js = get(f'{API}proposicoes/{pid}', 'camara-proposicao')
    d = (js or {}).get('dados') or {}
    if not d: continue
    st = d.get('statusProposicao') or {}
    props[pid] = {'id': pid, 's': d.get('siglaTipo', ''), 'n': str(d.get('numero', '')), 'a': str(d.get('ano', '')), 'e': d.get('ementa', ''),
                  'ap': (d.get('dataApresentacao') or '')[:10], 'st': st.get('descricaoSituacao', ''), 'std': (st.get('dataHora') or '')[:10],
                  'tram': st.get('descricaoTramitacao', ''), 'teor': d.get('urlInteiroTeor', '')}
print(f'Câmara: {len(props)} proposições guardadas', flush=True)

def autoria(pid):
    rs = sorted(autores.get(pid, []), key=lambda x: int(col(x, 'ordemAssinatura') or 99))
    if not rs: return 'Não informado'
    r = rs[0]; nome = col(r, 'nomeAutor')
    if norm(nome) == 'PODER EXECUTIVO': return 'Poder Executivo'
    p, uf = col(r, 'siglaPartidoAutor'), col(r, 'siglaUFAutor')
    tipo = norm(col(r, 'tipoAutor'))
    pre = 'Dep. ' if 'DEPUTAD' in tipo else 'Sen. ' if 'SENADOR' in tipo else ''
    out = pre + nome + (f' ({p}-{uf})' if p and uf else f' ({p})' if p else '')
    return out + (f' e outros' if len(rs) > 1 else '')

def slug(s, n, a): return f'{s.lower()}-{int(n)}-{a}' if str(n).isdigit() else f'{s.lower()}-{n}-{a}'

def principais_de(vs):
    """As votações principais de uma lista (uma por dia, a de mais peso) e o placar a mostrar."""
    por_dia = {}
    for v in sorted(vs, key=lambda x: (x['d'], x['h'])):
        w = peso(v['desc'])
        k = (w, 1 if any(placar(v)) else 0)
        if w and (v['d'] not in por_dia or k >= por_dia[v['d']][0]): por_dia[v['d']] = (k, v)
    principais = [v for _, v in sorted(por_dia.values(), key=lambda x: (x[1]['d'], x[1]['h']))]
    votes = None
    if principais:
        # a última votação principal; se ela não tem placar e uma anterior do mesmo peso tem, mostra a que tem números
        fortes = [x for x in principais if peso(x['desc']) == 3]
        com = [x for x in fortes if any(placar(x))]
        v = com[-1] if com else fortes[-1] if fortes else principais[-1]
        sim, nao = placar(v)
        dn = norm(v['desc'])
        res = re.split(r'\.\s*Sim:|\. Sim|\.\s*$', re.sub(r'\s+', ' ', v['desc']).strip(), flags=re.I)[0].strip()
        if len(res) > 120: res = res[:120].rsplit(' ', 1)[0] + '…'
        if not res: res = 'Rejeitado' if 'REJEITAD' in dn else 'Aprovado' if ('APROVAD' in dn or v['ap'] == '1') else 'Não informado'
        if not (sim or nao) and 'UNANIMIDADE' in dn and 'unanimidade' not in res.lower(): res += ' por unanimidade'
        votes = {'label': f'Câmara · Plenário, {br(v["d"])}', 'result': res, '_d': v['d']}
        if sim or nao: votes['tally'] = [['Votação', sim, nao]]
        else: votes['note'] = 'Placar não divulgado nos dados abertos (votação simbólica ou sem registro nominal).'
    return principais, votes

# a proposta votada "dentro" de outra (a PEC do Senado apensada a uma PEC antiga da Câmara: a votação fica registrada na
# antiga, mas a descrição diz "Aprovada, em primeiro turno, a Proposta de Emenda à Constituição nº 26, de 2026"):
# a votação vai para o cartão da proposta que a descrição nomeia
SIGLA_DE = {'PROPOSTA DE EMENDA A CONSTITUICAO': 'PEC', 'PROJETO DE LEI COMPLEMENTAR': 'PLP', 'PROJETO DE LEI': 'PL',
            'MEDIDA PROVISORIA': 'MPV', 'PROJETO DE DECRETO LEGISLATIVO': 'PDL'}
def nomeada(desc):
    m = re.search(r'(PROPOSTA DE EMENDA A CONSTITUICAO|PROJETO DE LEI COMPLEMENTAR|PROJETO DE LEI|MEDIDA PROVISORIA|PROJETO DE DECRETO LEGISLATIVO)\s+N[O.º°]*\s*(\d[\d.]*),?\s+DE\s+(\d{4})', norm(desc))
    return (SIGLA_DE[m.group(1)], str(int(m.group(2).replace('.', ''))), m.group(3)) if m else None
desvio = {}
for pid, vids in alvo.items():
    p = props.get(pid)
    if not p: continue
    for vid in list(vids):
        nm = nomeada(votacoes.get(vid, {}).get('desc', '')) if vid in votacoes else None
        if nm and (nm[0], nm[1], nm[2]) != (p['s'], str(int(p['n'])) if str(p['n']).isdigit() else p['n'], p['a']):
            vids.remove(vid); desvio.setdefault(slug(*nm), []).append(votacoes[vid])

cards = {}
def novo(sl, **kw):
    c = {'house': 'camara', 'type': '', 'code': '', 'title': '', 'summary': '', 'author': 'Não informado', 'rapporteur': 'Não informado',
         'status': 'Não informado', 'steps': [], 'links': [], 'sources': [], 'auto': 1}
    old = cards.get(sl)
    c.update(kw)
    if old:
        # o mesmo número nas duas Casas (PEC do Senado que chega à Câmara, por exemplo): junta as etapas, os links e a votação mais recente
        for st in old['steps']:
            if st not in c['steps']: c['steps'].append(st)
        c['steps'].sort(key=lambda x: x[0])
        fim = [st for st in c['steps'] if 'data do registro na Câmara' in st[1]]
        if len(fim) > 1: c['steps'] = [st for st in c['steps'] if st not in fim[1:]]
        c['links'] += [l for l in old['links'] if l not in c['links']]; c['sources'] += [x for x in old['sources'] if x not in c['sources']]
        if old.get('votes') and (not c.get('votes') or old['votes'].get('_d', '') > c['votes'].get('_d', '')): c['votes'] = old['votes']
        if old['house'] == 'exec': c['house'] = 'exec'
    cards[sl] = c; return c

for pid, p in props.items():
    s, n, a = p['s'], p['n'], p['a']
    if s not in TIPOS or not n or not a: continue
    # outorgas de rádio e TV (centenas por ano, aprovadas sem votação em Plenário) ficam de fora
    if s == 'PDL' and re.search(r'RADIODIFUS|RADIO COMUNIT|SERVICO DE RETRANSMISSAO|SONS E IMAGENS', norm(p['e'])) and not alvo.get(pid): continue
    aut = autoria(pid)
    exe = aut == 'Poder Executivo' or s == 'MPV'
    ficha = f'https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao={pid}'
    st = situacao(p['st'])
    steps = []
    if p['ap']:
        if s == 'MPV': steps.append([p['ap'], 'Presidente edita a MP, publicada no Diário Oficial'])
        elif exe: steps.append([p['ap'], 'Projeto enviado pelo Governo à Câmara'])
        elif norm(aut).startswith('SENADO'): steps.append([p['ap'], 'Chega à Câmara, vinda do Senado'])
        else: steps.append([p['ap'], 'Apresentado na Câmara'])
    principais, votes = principais_de([votacoes[v] for v in alvo.get(pid, []) if v in votacoes])
    for v in principais:
        txt = re.sub(r'\s+', ' ', v['desc']).strip().rstrip('.')
        steps.append([v['d'], f'Câmara: {txt[:200]}'])
    # fim do caminho, pela situação atual
    sn = norm(p['st'])
    if p['std']:
        if 'NORMA JURIDICA' in sn:
            if s == 'PEC': steps.append([p['std'], 'Congresso promulga a emenda constitucional (data do registro na Câmara)'])
            elif s == 'PDL': steps.append([p['std'], 'Congresso promulga o decreto legislativo (data do registro na Câmara)'])
            else: steps.append([p['std'], 'Sancionado; vira lei (data do registro na Câmara)'])
            st = 'Emenda promulgada' if s == 'PEC' else 'Promulgado' if s == 'PDL' else 'Sancionado; virou lei'
        elif 'SANCAO' in sn: steps.append([p['std'], 'Câmara envia o texto à sanção do presidente'])
        elif 'SENADO' in sn and 'APRECIACAO' in sn: steps.append([p['std'], 'Câmara: segue ao Senado'])
        elif re.search(r'PERD|VIGENCIA ENCERRADA', sn): steps.append([p['std'], 'Congresso: MP perde a validade'])
        elif 'ARQUIVAD' in sn: steps.append([p['std'], 'Câmara: arquivado'])
    # sem nada além da apresentação e fora do mandato: não entra
    if not (p['ap'] >= INICIO or principais or ('NORMA JURIDICA' in sn and p['std'] >= INICIO)): continue
    steps.sort(key=lambda x: x[0])
    links = [{'l': 'Ficha de tramitação na Câmara', 'u': ficha}]
    if p['teor']: links.append({'l': 'Texto original (PDF)', 'u': p['teor']})
    c = novo(slug(s, n, a), house='exec' if exe else 'camara', type=NOME_TIPO[s], code=f'{"MP" if s == "MPV" else s} {n}/{a}',
             title=titulo(p['e'], s) or f'{NOME_TIPO[s]} {n}/{a}', summary=('Ementa oficial: ' + p['e']) if p['e'] else 'Não informado',
             author=aut, status=st, steps=steps, links=links,
             sources=[{'l': f'Dados abertos da Câmara dos Deputados: {s} {n}/{a}', 'u': ficha}])
    if votes: c['votes'] = votes
    nm = norma_de(' '.join([p.get('desp') or '', p.get('tram') or '', p.get('st') or '']))
    if nm: c['norma'] = nm
print(f'Câmara: {len(cards)} cartões', flush=True)

# ---------- Senado: votações do Plenário ----------
sen_vot = []
d0 = datetime.date.fromisoformat(INICIO_LEG)
while d0 <= HOJE:
    d1 = min(HOJE, (d0.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1))
    js = get(f'{SEN}votacao?' + urllib.parse.urlencode({'dataInicio': d0.isoformat(), 'dataFim': d1.isoformat()}), 'senado-votacao')
    lst = js if isinstance(js, list) else (listas(js, 'codigoSessaoVotacao') or [[]])[0] if js else []
    sen_vot += [x for x in lst if isinstance(x, dict)]
    d0 = d1 + datetime.timedelta(days=1)
print(f'Senado: {len(sen_vot)} votações', flush=True)

def ident(v):
    s = achar(v, 'sigla', 'siglaMateria', 'SiglaMateria', 'siglaTipoMateria'); n = achar(v, 'numero', 'numeroMateria', 'NumeroMateria'); a = achar(v, 'ano', 'anoMateria', 'AnoMateria')
    if not (s and n and a):
        m = re.search(r'\b([A-Z]{2,4})\s+(\d+)/(\d{4})', str(achar(v, 'identificacao', 'identificacaoMateria', 'materia') or ''))
        if m: s, n, a = m.groups()
    if not (s and n and a): return None
    return SIGLA_SEN.get(str(s).upper().strip()), str(int(str(n))) if str(n).isdigit() else str(n), str(a)

sen_info = {}
for v in sen_vot:
    idt = ident(v)
    if not idt or not idt[0]: continue
    s, n, a = idt
    data = str(achar(v, 'dataSessao', 'dataHoraInicio', 'data') or '')[:10]
    if not (INICIO_LEG <= data <= FIM): continue
    desc = re.sub(r'\s+', ' ', str(achar(v, 'descricaoVotacao', 'descricao') or '')).strip().rstrip('.')
    lista = v.get('votos') or []
    vals = [norm(achar(x, 'siglaVotoParlamentar', 'descricaoVotoParlamentar', 'voto') or '') for x in lista]
    sim = achar(v, 'totalVotosSim', 'votosSim'); nao = achar(v, 'totalVotosNao', 'votosNao')
    sim = int(sim) if str(sim or '').isdigit() else sum(x == 'SIM' for x in vals)
    nao = int(nao) if str(nao or '').isdigit() else sum(x in ('NAO',) for x in vals)
    res = norm(achar(v, 'resultadoVotacao', 'resultado', 'descricaoResultado') or '')
    res = 'Aprovado' if res.startswith('A') else 'Rejeitado' if res.startswith('R') else ('Aprovado' if sim > nao else 'Rejeitado' if nao > sim else 'Não informado')
    cod = achar(v, 'codigoMateria', 'CodigoMateria')
    dn = norm(desc)
    principal = not re.search(r'DESTACAD|DESTAQUE|REQUERIMENTO(?!.*URGENCIA)|ADIAMENTO|CALENDARIO ESPECIAL|EMENDA N\S*\s*\d+(?!.*SUBSTITUTIVO)|ART\. \d+ D|CAPITULO|DISPOSITIVO', dn)
    sen_info.setdefault((s, n, a), []).append({'d': data, 'desc': desc, 'sim': sim, 'nao': nao, 'res': res, 'cod': cod, 'p': principal,
                                               'e': str(v.get('ementa') or ''), 'ap': str(v.get('dataApresentacao') or '')[:10]})

for (s, n, a), todas in sen_info.items():
    todas.sort(key=lambda x: x['d'])
    vs = [x for x in todas if x['p']]
    if not vs:
        x = dict(todas[-1]); x['desc'] = 'votação nominal de destaques ou requerimentos no Plenário'; x['res'] = 'ver a matéria'; x['nv'] = 1; vs = [x]
    sl = slug(s, n, a)
    cod = next((x['cod'] for x in vs if x['cod']), None)
    pag = f'https://www25.senado.leg.br/web/atividade/materias/-/materia/{cod}' if cod else 'https://www25.senado.leg.br/web/atividade/materias'
    c = cards.get(sl)
    if not c:
        pr = get(f'{SEN}processo?' + urllib.parse.urlencode({'sigla': 'PL' if s == 'PL' else s, 'numero': n, 'ano': a}), 'senado-processo')
        info = next((x for x in (pr if isinstance(pr, list) else []) if norm(x.get('identificacao', '')).endswith(f'{n}/{a}')), None) or {}
        e = info.get('ementa') or next((x['e'] for x in todas if x['e']), '')
        ap = (info.get('dataApresentacao') or '')[:10] or next((x['ap'] for x in todas if x['ap']), '')
        c = novo(sl, house='senado', type=NOME_TIPO.get(s, s), code=f'{"MP" if s == "MPV" else s} {n}/{a}',
                 title=((info.get('apelido') or '').strip()[:1].upper() + (info.get('apelido') or '').strip()[1:]) or titulo(e, s) or f'{NOME_TIPO.get(s, s)} {n}/{a}',
                 summary=('Ementa oficial: ' + e) if e else 'Não informado', author=(info.get('autoria') or 'Não informado').strip()[:120],
                 status=frase(info.get('situacaoAtual')) or 'Não informado',
                 steps=[[ap, 'Apresentado no Senado']] if ap else [], links=[{'l': 'Matéria no Senado', 'u': pag}],
                 sources=[{'l': f'Dados abertos do Senado Federal: {s} {n}/{a}', 'u': pag}])
        if c['status'] == 'Não informado' and vs[-1]['res'] != 'Não informado': c['status'] = f'{vs[-1]["res"]} no Plenário do Senado'
    else:
        c['links'].append({'l': 'Matéria no Senado', 'u': pag})
        c['sources'].append({'l': f'Dados abertos do Senado Federal: {s} {n}/{a}', 'u': pag})
    dias = {}
    for x in vs: dias[x['d']] = x
    for x in dias.values():
        if not any(st[0] == x['d'] and st[1].startswith('Senado') for st in c['steps']):
            c['steps'].append([x['d'], f'Senado: {x["desc"][:200] or "votação no Plenário"} ({x["res"].lower()})'])
    c['steps'].sort(key=lambda x: x[0])
    last = vs[-1]
    if last.get('nv'): continue
    if not c.get('votes') or last['d'] >= (re.search(r'(\d{2})/(\d{2})/(\d{4})', c['votes']['label']) and '-'.join(reversed(re.search(r'(\d{2})/(\d{2})/(\d{4})', c['votes']['label']).groups())) or ''):
        c['votes'] = {'label': f'Senado · Plenário, {br(last["d"])}', 'result': last['res'], '_d': last['d']}
        if last['sim'] or last['nao']: c['votes']['tally'] = [['Votação', last['sim'], last['nao']]]
for sl, vs in desvio.items():
    c = cards.get(sl)
    if not c: continue
    principais, votes = principais_de(vs)
    for v in principais:
        st = [v['d'], 'Câmara: ' + re.sub(r'\s+', ' ', v['desc']).strip().rstrip('.')[:200]]
        if st not in c['steps']: c['steps'].append(st)
    c['steps'].sort(key=lambda x: x[0])
    if votes and (not c.get('votes') or votes['_d'] >= c['votes'].get('_d', '0')):
        r = norm(votes['result'])
        c['votes'] = votes
        c['status'] = ('Aprovada na Câmara em 2º turno' if 'SEGUNDO TURNO' in r else 'Aprovada na Câmara em 1º turno; falta o 2º') if 'APROVAD' in r and 'TURNO' in r \
            else 'Câmara: ' + votes['result']
print(f'Câmara: {sum(len(v) for v in desvio.values())} votações registradas em outra proposta, levadas ao cartão da que votaram', flush=True)
for c in cards.values():
    (c.get('votes') or {}).pop('_d', None)
    for k in ('rapporteur', 'author'):
        if c.get(k) == 'Não informado': del c[k]
print(f'Total: {len(cards)} cartões', flush=True)

# ---------- Diário Oficial: normas publicadas ----------
# A base de Legislação Federal do Senado (dados abertos) registra cada norma com a publicação no Diário Oficial da União
# (data, página e link para a página oficial da Imprensa Nacional). O site da Imprensa Nacional recusa os servidores do
# GitHub; a base do Senado é o caminho aberto. Cada norma vira etapa do cartão da proposta que a originou (achada pelo
# despacho da Câmara, "Transformado na Lei Ordinária 15564/2026") ou um cartão próprio: decretos, leis sem proposta no
# arquivo, acórdãos do STF em ações de controle de constitucionalidade (ADI, ADC, ADPF).

normas = []
tipos = get(f'{SEN}legislacao/tiposNorma.json', 'normas-tipos')
vetos = [x.get('Sigla') for x in itens(tipos, 'Sigla') if str(x.get('Descricao', '')).startswith('Mensagem de Veto')]
for ano in range(int(INICIO[:4]), HOJE.year + 1):
    for t in list(NORMA_TIPO) + vetos:
        js = get(f'{SEN}legislacao/lista.json?' + urllib.parse.urlencode({'ano': ano, 'tipo': t}), 'normas-lista')
        docs = itens(js, 'normaNome')
        for d in docs:
            if isinstance(d, dict): normas.append(dict(d, _t=t))
print(f'Diário Oficial: {len(normas)} normas na base de Legislação Federal', flush=True)

def publicacao(d):
    """Data, página e link da publicação original no Diário Oficial (detalhe da norma; só para as recentes)."""
    js = get(f'{SEN}legislacao/{d["id"]}.json', 'normas-detalhe')
    pubs = itens(js, 'siglaFonte')
    p = next((x for x in pubs if str(x.get('siglaFonte', '')).startswith('DOU') and 'Original' in str(x.get('dispositivo', ''))), None) or \
        next((x for x in pubs if str(x.get('siglaFonte', '')).startswith('DOU')), None)
    if not p: return None
    return {'d': iso(p.get('data')), 'pag': p.get('pagina') or '', 'u': p.get('urlPubOficial') or '',
            'extra': 'Extra' in str(p.get('fonte', '')) or 'Edição extra' in str(p.get('fonte', ''))}

corte_pub = (HOJE - datetime.timedelta(days=75)).isoformat()
stf_por_texto = {}
detalhes = 0
PARADAS = set('ALTERA INSTITUI DISPOE SOBRE PARA COMO PELA PELO DOS DAS NOS NAS COM QUE LEI ESTABELECE CRIA PREVER PREVE DETERMINA AUTORIZA DENOMINA'.split())
def palavras(e): return {w for w in re.findall(r'[A-Z0-9]{4,}', norm(e).split('NOVA EMENTA:')[-1]) if w not in PARADAS}
# a mesma proposta com números diferentes nas duas Casas (a PEC do Senado que ganha outro número na Câmara): um cartão só,
# com o número do Senado, as etapas das duas Casas e o número da Câmara em `aka`
so_senado = [k for k, c in cards.items() if c['steps'] and c['steps'][0][1] == 'Apresentado no Senado' and not any(st[1].startswith('Câmara') for st in c['steps'])]
vindas = [k for k, c in cards.items() if any(st[1] == 'Chega à Câmara, vinda do Senado' for st in c['steps'])]
for ks in so_senado:
    cs = cards.get(ks); ps = palavras(cs.get('summary', ''))
    if not cs or len(ps) < 4: continue
    melhor, nota = None, 0.0
    for kc in vindas:
        cc = cards.get(kc)
        if not cc or kc == ks or kc.split('-')[0] != ks.split('-')[0]: continue
        pc = palavras(cc.get('summary', '')); j = len(ps & pc) / len(ps | pc) if pc else 0
        if j > nota: melhor, nota = kc, j
    if melhor and nota >= 0.55:
        cc = cards.pop(melhor)
        for st in cc['steps']:
            if st not in cs['steps']: cs['steps'].append(st)
        cs['steps'].sort(key=lambda x: x[0])
        cs['links'] += [l for l in cc['links'] if l not in cs['links']]; cs['sources'] += [x for x in cc['sources'] if x not in cs['sources']]
        if cc.get('votes'): cs['votes'] = cc['votes']
        cs['status'] = cc.get('status') or cs['status']
        cs['code'] = f"{cs['code']} (na Câmara, {cc['code']})"; cs['aka'] = [melhor]
        if cc.get('norma'): cs['norma'] = cc['norma']
        vindas.remove(melhor)
por_norma = {c['norma']: k for k, c in cards.items() if c.get('norma')}
# sem o número no despacho: a proposição que virou norma com a mesma ementa (a lei repete a ementa do projeto, ou a "nova ementa")
def chave_ementa(e):
    e = norm(e).split('NOVA EMENTA:')[-1]
    return re.sub(r'[^A-Z0-9]', '', e)[:90]
# por fim, a proposta registrada como norma na Câmara poucos dias depois da assinatura, com as mesmas palavras na ementa
registradas = [(k, st[0]) for k, c in cards.items() for st in c['steps'] if 'data do registro na Câmara' in st[1]]
def parecida(e, ass):
    pe = palavras(e)
    if len(pe) < 2: return None
    d0 = datetime.date.fromisoformat(ass)
    melhor, nota = None, 0.0
    for k, d in registradas:
        if cards[k].get('_nm') or not (-3 <= (datetime.date.fromisoformat(d) - d0).days <= 25): continue
        pk = palavras(cards[k].get('summary', ''))
        if not pk: continue
        j = len(pe & pk) / len(pe | pk)
        if j > nota: melhor, nota = k, j
    return melhor if nota >= 0.45 else None
por_ementa = {}
for k, c in cards.items():
    if c.get('norma') or not re.search(r'virou|sancionad|promulgad|norma', c.get('status', ''), re.I): continue
    for e in {c.get('summary', '').replace('Ementa oficial: ', ''), c.get('summary', '').split('NOVA EMENTA:')[-1]}:
        if len(chave_ementa(e)) > 30: por_ementa.setdefault(chave_ementa(e), k)
for d in sorted(normas, key=lambda x: iso(x.get('dataassinatura')), reverse=True):
    t = d['_t']; ass = iso(d.get('dataassinatura')); num = str(d.get('numero') or '')
    if not ass or ass < INICIO or ass > FIM or not num.isdigit(): continue
    e = re.sub(r'\s+', ' ', str(d.get('ementa') or '')).strip()
    if t == 'DLG' and re.search(r'RADIODIFUS|RADIO COMUNIT|RETRANSMISSAO|SONS E IMAGENS', norm(e)): continue
    pub = None
    if ass >= corte_pub and detalhes < 500: pub = publicacao(d); detalhes += 1
    texto = f'https://normas.leg.br/?urn=urn:lex:br:federal:{d.get("apelido", "")}'
    url = (d.get('urlDocumento') or '') or texto
    fonte_dou = {'l': f'Diário Oficial da União de {br(pub["d"])}{", edição extra" if pub["extra"] else ""}{", p. " + str(pub["pag"]) if pub["pag"] else ""}', 'u': pub['u']} if pub and pub['u'] else None
    fonte_base = {'l': f'{d.get("normaNome", "")} · Legislação Federal (Senado)', 'u': f'https://legis.senado.leg.br/norma/{d["id"]}'}
    pubtxt = lambda nome: [pub['d'], f'{nome} publicad{"a" if nome.split()[0] in ("Lei", "Emenda", "Medida") else "o"} no Diário Oficial da União'] if pub and pub['d'] else None
    if t in vetos:
        m = re.search(r'Projeto de Lei(?: Complementar)?\s*(?:n[º°o.]*\s*)?([\d.]+),? de (\d{4})', e, re.I)
        tot = 'Total' in str(d.get('descricao', '')) or 'TOTAL' in norm(e[:80])
        if not m: continue
        pre = 'plp' if 'Complementar' in m.group(0) else 'pl'
        sl = f'{pre}-{int(m.group(1).replace(".", ""))}-{m.group(2)}'
        c = cards.get(sl)
        if not c: continue
        passo = [ass, f'Presidente veta {"todo o texto" if tot else "parte do texto"} (mensagem de veto nº {num})']
        if passo not in c['steps']: c['steps'].append(passo); c['steps'].sort(key=lambda x: x[0])
        if tot: c['status'] = 'Vetado; o veto vai ao Congresso'
        if fonte_dou and fonte_dou not in c['sources']: c['sources'].append(fonte_dou)
        continue
    pre, nome, cod, casa = NORMA_TIPO[t]
    numf = milhar(num) if t not in ('MPV',) else milhar(num)
    codigo = f'{cod} {numf}/{ass[:4]}' if casa != 'stf' else f'{cod} {numf}'
    nome_ato = f'{nome} nº {numf}/{ass[:4]}' if casa != 'stf' else f'{cod} {numf}'
    if casa == 'stf':
        sl = f'{pre}-{num}'
        # um julgamento conjunto (ADPFs 1.185 e 1.241) tem o mesmo acórdão: um cartão só, com os dois números
        irma = stf_por_texto.get(e[:300]) if len(e) > 80 else None
        if irma and irma in cards and irma != sl:
            c = cards[irma]
            if codigo not in c['code']: c['code'] += f' e {codigo}'
            continue
        if len(e) > 80: stf_por_texto[e[:300]] = sl
        res = re.split(r'(?<=[a-z])\.\s', e, 1)[0]
        passos = [[ass, 'STF julga a ação (acórdão do Plenário)']]
        if pub and pub['d']: passos.append([pub['d'], 'Decisão publicada no Diário Oficial da União'])
        c = cards.get(sl) or novo(sl, house='stf', type=nome, code=codigo, title=f'Julgamento da {cod} {numf}',
                                  summary=('Decisão do Plenário: ' + (e[:700].rsplit(' ', 1)[0] + '…' if len(e) > 700 else e)) if e else 'Não informado',
                                  author='Não informado', status='Julgado pelo Plenário do STF', steps=[], links=[], sources=[])
        c['dou'] = passos
        for st in passos:
            if st not in c['steps']: c['steps'].append(st)
        c['links'].append({'l': 'Acórdão na base de Legislação Federal', 'u': fonte_base['u']})
        for f in (fonte_dou, fonte_base):
            if f and f not in c['sources']: c['sources'].append(f)
        continue
    if t == 'MPV':
        sl = f'mpv-{num}-{ass[:4]}'
        passos = [[ass, 'Presidente edita a MP']] + ([pubtxt('Medida Provisória')] if pubtxt('Medida Provisória') else [])
    elif t == 'DEC':
        sl = f'dec-{num}-{ass[:4]}'
        passos = [[ass, 'Presidente assina o decreto']] + ([pubtxt('Decreto')] if pubtxt('Decreto') else [])
    elif t in ('EMC', 'DLG'):
        sl = f'{pre}-{num}-{ass[:4]}'
        passos = [[ass, f'Congresso promulga {"a emenda constitucional" if t == "EMC" else "o decreto legislativo"}']] + ([pubtxt(nome)] if pubtxt(nome) else [])
    else:
        sl = f'{pre}-{num}-{ass[:4]}'
        passos = [[ass, f'Presidente sanciona a {nome.lower()}']] + ([pubtxt(nome)] if pubtxt(nome) else [])
    host = por_norma.get(sl) or (sl if t == 'MPV' and sl in cards else None) or (por_ementa.get(chave_ementa(e)) if t in ('LEI', 'LCP', 'EMC', 'DLG') else None)
    if not host and t in ('LEI', 'LCP', 'EMC', 'DLG'): host = parecida(e, ass)
    if host and t != 'MPV' and cards[host].get('_nm'): host = None   # a proposta já recebeu outra norma
    if host and t != 'MPV': cards[host]['_nm'] = sl
    if host:
        c = cards[host]
        if t != 'MPV':
            # a data exata da sanção ou promulgação substitui a do registro na Câmara
            c['steps'] = [st for st in c['steps'] if 'data do registro na Câmara' not in st[1]]
            c['status'] = {'EMC': 'Promulgada', 'DLG': 'Promulgado'}.get(t, 'Sancionado') + f': {nome_ato}'
            if c['house'] == 'camara' and t in ('LEI', 'LCP'): pass
        else:
            c['steps'] = [st for st in c['steps'] if not st[1].startswith('Presidente edita a MP, publicada')]
            if c.get('status') in (None, '', 'Não informado'): c['status'] = 'Em vigor; aguarda o Congresso'
    else:
        st0 = {'MPV': 'Em vigor; aguarda o Congresso', 'DEC': 'Em vigor', 'EMC': 'Promulgada; em vigor', 'DLG': 'Promulgado; em vigor'}.get(t, 'Sancionada; em vigor')
        c = novo(sl, house=casa, type=nome, code=codigo, title=titulo(e, t) or nome_ato,
                 summary=('Ementa oficial: ' + e) if e else 'Não informado', author='Presidente da República' if casa == 'exec' else 'Congresso Nacional',
                 status=st0, steps=[], links=[], sources=[])
    c['dou'] = [x for x in passos if x]
    for st in c['dou']:
        if st not in c['steps']: c['steps'].append(st)
    c['steps'].sort(key=lambda x: x[0])
    if not host or t != 'MPV': c['code_norma'] = codigo
    for l in ([{'l': 'Página do Diário Oficial', 'u': pub['u']}] if pub and pub['u'] else []) + [{'l': 'Texto da norma', 'u': url}]:
        if l not in c['links']: c['links'].append(l)
    for f in (fonte_dou, fonte_base):
        if f and f not in c['sources']: c['sources'].append(f)
for c in cards.values(): c.pop('_nm', None)
print(f'Diário Oficial: {detalhes} publicações conferidas; {len(cards)} cartões', flush=True)

# ---------- grava ----------
OUT.mkdir(exist_ok=True)
amostra['_erros'] = log[:60]
(OUT / 'projetos-amostra.json').write_text(json.dumps(amostra, ensure_ascii=False, indent=1)[:60000], encoding='utf-8')
if len(cards) < 100:
    print('Poucos cartões; arquivo anterior mantido.', log[:10]); sys.exit(0)
# arquivo pequeno para a página inicial: só os cartões tratados nos últimos 45 dias (o resto carrega quando a pessoa pede)
corte = (HOJE - datetime.timedelta(days=45)).isoformat()
recentes = {k: c for k, c in cards.items() if max((st[0] for st in c['steps']), default='') >= corte}
(OUT / 'projetos-recentes.json').write_text(json.dumps({'atualizado': datetime.datetime.now(BR).isoformat(timespec='minutes'), 'inicio': INICIO,
                                                        'total': len(recentes), 'projetos': recentes}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
(OUT / 'projetos.json').write_text(json.dumps({'atualizado': datetime.datetime.now(BR).isoformat(timespec='minutes'), 'inicio': INICIO,
                                               'total': len(cards), 'projetos': cards, 'erros': log[:40]},
                                              ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
print(json.dumps({'cartoes': len(cards), 'camara': sum(c['house'] == 'camara' for c in cards.values()),
                  'senado': sum(c['house'] == 'senado' for c in cards.values()), 'exec': sum(c['house'] == 'exec' for c in cards.values()),
                  'com_placar': sum('tally' in (c.get('votes') or {}) for c in cards.values()), 'erros': log[:8]}, ensure_ascii=False))
