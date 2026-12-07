"""Notícias da cidade: tudo o que sai sobre São Paulo que ajuda a saber o que está acontecendo, grande ou pequeno.

Pedido de Pedro (03/12/2026): o monitor lia pouca notícia. Esta coleta é separada dele e NUNCA manda mensagem: só grava estado/cidade.json,
que o Faro mostra em Notícias > Tudo da cidade. Roda a cada hora (.github/workflows/cidade.yml).
Lê o RSS público de jornais e portais (o robots.txt foi conferido em 03/12/2026) e buscas no Google Notícias que o monitor não faz.

  python cidade.py           rodada normal
  python cidade.py --teste   não grava, só mostra
"""
import html
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import agenda as A
import agenda_fontes as F
from buscas import BUSCAS, INTERIOR, OUTRO_LUGAR, SAO_PAULO
from monitor import buscar, chave, tem

AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(AQUI, "estado", "cidade.json")
DIAS, MAX = 30, 6000
POR_RODADA = 40  # buscas no Google Notícias por rodada; o resto fica para a próxima hora (209 buscas: volta a cada ~5 rodadas)

# Recusam o servidor do GitHub (chegam pelo Google Notícias): Metrô CPTM, Repórter Diário, Mercado & Eventos, IT Forum e Webrun.
# (nome, endereço do RSS, é jornal da cidade?). No jornal da cidade a manchete não precisa dizer "São Paulo".
FEEDS = [
    ("Folha de S.Paulo", "https://feeds.folha.uol.com.br/cotidiano/rss091.xml", False), ("Folha Ilustrada", "https://feeds.folha.uol.com.br/ilustrada/rss091.xml", False), ("Folha Turismo", "https://feeds.folha.uol.com.br/turismo/rss091.xml", False),
    ("Veja São Paulo", "https://vejasp.abril.com.br/feed/", True), ("Metrópoles São Paulo", "https://www.metropoles.com/sao-paulo/feed", True), ("Agência SP", "https://www.agenciasp.sp.gov.br/feed/", True), ("Gazeta de S.Paulo", "https://www.gazetasp.com.br/rss", False),
    ("Catraca Livre", "https://catracalivre.com.br/feed/", False), ("São Paulo Secreto", "https://saopaulosecreto.com/feed/", True), ("SP City", "https://spcity.com.br/feed/", True), ("São Paulo para Crianças", "https://saopauloparacriancas.com.br/feed/", True),
    ("Mobilidade Sampa", "https://mobilidadesampa.com.br/feed/", True), ("Via Trolebus", "https://viatrolebus.com.br/feed/", True), ("Diário do Transporte", "https://diariodotransporte.com.br/feed/", False),
    ("Jornal da Orla (Santos)", "https://jornaldaorla.com.br/feed/", True), ("Diário do Litoral", "https://www.diariodolitoral.com.br/rss", False), ("Juicy Santos", "https://www.juicysantos.com.br/feed/", True),
    ("Jornal Zona Sul", "https://www.jornalzonasul.com.br/feed/", True), ("Jornal da USP", "https://jornal.usp.br/feed/", False),
    ("Hotelier News", "https://www.hoteliernews.com.br/feed/", False), ("Revista Hotéis", "https://www.revistahoteis.com.br/feed/", False), ("Portal Radar", "https://www.portalradar.com.br/feed/", False),
    ("Promoview", "https://www.promoview.com.br/feed", False), ("Propmark", "https://propmark.com.br/feed/", False), ("Meio & Mensagem", "https://www.meioemensagem.com.br/feed", False), ("Mercado & Consumo", "https://mercadoeconsumo.com.br/feed/", False),
    ("Startups", "https://startups.com.br/feed/", False), ("Startupi", "https://startupi.com.br/feed/", False), ("TI Inside", "https://tiinside.com.br/feed/", False),
    ("Tenho Mais Discos", "https://www.tenhomaisdiscosqueamigos.com/feed/", False), ("Popline", "https://portalpopline.com.br/feed/", False), ("Wikimetal", "https://www.wikimetal.com.br/feed/", False), ("Igor Miranda", "https://igormiranda.com.br/feed/", False),
    ("Rolling Stone Brasil", "https://rollingstone.com.br/feed/", False), ("Prazeres da Mesa", "https://www.prazeresdamesa.com.br/feed/", False), ("CNN Brasil", "https://www.cnnbrasil.com.br/feed/", False), ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/geral/feed.xml", False),
]

# Buscas no Google Notícias que o monitor não faz: evento pequeno, de empresa e de bairro
_BAIRROS = "Pinheiros|Vila Madalena|Itaim Bibi|Vila Olímpia|Berrini Brooklin|Avenida Paulista|Bela Vista|Consolação|Jardins|Moema|Vila Mariana|Liberdade|República centro|Brás|Bom Retiro|Mooca|Tatuapé|Santana|Barra Funda|Lapa|Butantã|Morumbi|Santo Amaro|Ipiranga|Itaquera|Higienópolis|Santa Cecília|Interlagos".split("|")
CONSULTAS = [f"{t} São Paulo" for t in (
    "networking evento empresários", "encontro de líderes", "summit", "fórum empresarial", "evento corporativo", "convenção de vendas", "evento B2B", "rodada de negócios", "encontro de startups", "hackathon", "meetup tecnologia", "evento inteligência artificial",
    "conferência tecnologia", "workshop presencial", "seminário", "simpósio", "congresso médico", "jornada odontologia", "evento jurídico OAB", "evento varejo", "evento marketing publicidade", "evento RH gestão de pessoas", "evento franquias", "evento agronegócio",
    "evento mercado financeiro", "evento sustentabilidade ESG", "evento logística", "evento construção civil arquitetura", "feira de noivas", "feira de artesanato", "feira gastronômica", "feira de vinhos", "feira de adoção", "feira de empreendedores", "lançamento de produto evento", "inauguração loja",
    "pop-up store", "ativação de marca", "abre as portas restaurante", "novo hotel inauguração", "exposição abre", "museu programação", "teatro estreia", "peça em cartaz", "mostra de cinema", "lançamento de livro", "feira literária", "concerto orquestra", "show gratuito", "Sesc programação",
    "roda de samba", "festa eletrônica", "baile funk festa", "bloco de carnaval ensaio", "ensaio escola de samba", "festa de rua", "feira livre cultural", "mercado de Natal", "iluminação de Natal", "corrida de rua domingo", "passeio ciclístico", "campeonato", "torneio", "evento gospel conferência",
    "encontro de carros antigos", "encontro geek cosplay", "evento gamer", "parque programação fim de semana", "interdição de vias evento", "CET evento bloqueio", "operação especial metrô evento", "ocupação hoteleira", "turistas esperados", "protesto manifestação avenida", "greve")]
CONSULTAS += [f"evento {b} São Paulo" for b in _BAIRROS]
# Os 96 distritos da capital (pedido de Pedro, 07/12/2026: achar o evento pequeno em cada lugar, Tucuruvi, Tremembé...). Os que já têm busca acima não repetem.
# CEUs, casas de cultura e bibliotecas da Prefeitura (07/12/2026): não há agenda pública que o robô consiga ler (o SPCultura recusa a conexão), então vêm pelo noticiário
CONSULTAS += ["CEU programação gratuita São Paulo", "CEUs atividades fim de semana São Paulo", "Casa de Cultura programação São Paulo", "casa de cultura zona leste show gratuito",
              "casa de cultura zona sul show gratuito", "casa de cultura zona norte show gratuito", "centro cultural periferia São Paulo programação", "biblioteca municipal programação São Paulo"]
_NA_BUSCA = {"Tremembé": "Tremembé zona norte", "São Miguel": "São Miguel Paulista"}  # sem isso vêm a série sobre a cidade de Tremembé e a ilha de São Miguel
CONSULTAS += [f"evento {_NA_BUSCA.get(n, n)} São Paulo" for _, n, *_ in A.DIST if not any(F.norm(n) == F.norm(b) for b in _BAIRROS)]
CONSULTAS += ["evento Santos litoral", "Santos Convention Center", "feira Santos", "show Santos Blue Med", "evento Guarulhos", "evento Barueri Alphaville", "evento Santo André São Bernardo", "evento Campinas feira congresso", "evento Osasco", "Expo Center Norte evento", "Distrito Anhembi evento",
              "São Paulo Expo evento", "Transamerica Expo evento", "Pro Magno evento", "Centro de Convenções Frei Caneca", "WTC Events Center São Paulo", "Villa Blue Tree evento", "Casa Petra evento", "Teatro B32", "Memorial da América Latina evento", "Parque Ibirapuera evento", "Bienal do Ibirapuera evento", "Parque Villa-Lobos evento",
              "Vale do Anhangabaú evento", "Cubo Itaú evento", "Arca Vila Leopoldina evento", "Komplexo Tempo evento", "Casa das Caldeiras evento", "Jockey Club São Paulo evento", "Cidade Matarazzo evento"]

# Assunto da notícia. A primeira regra que bate dá a cor; uma notícia pode ter mais de um assunto.
ASSUNTOS = [
    ("empresa", r"networking|summit|f[oó]rum|congresso|conven[cç][aã]o|confer[eê]ncia|simp[oó]sio|semin[aá]rio|workshop|meetup|hackathon|\bb2b\b|rodada de neg[oó]cio|encontro (de|com) (l[ií]der|executiv|empres|neg[oó]cio|startup|investidor)|evento corporativo|feira de neg[oó]cio|expositor|\bexpo\b|feir[aã]o|lan[cç]amento de produto|premia[cç][aã]o|media days?|innovation|\bday\b|evento(s)? (de|para) (tecnologia|marketing|varejo|startup|mercado|rh)"),
    ("evento", r"\bshows?\b|festival|\bfestas?\b|\bfeiras?\b|turn[eê]|ingresso|line-?up|exposi[cç]|\bmostra\b|espet[aá]culo|musical|\bpe[cç]a\b|\bteatro|concerto|orquestra|sarau|bienal|campeonato|torneio|\bcorrida|maratona|\bgp\b|rodeio|carnaval|\bbloco|r[eé]veillon|natal|parada|marcha|virada|stand-?up|stand up|ccxp|geek|anime|lollapalooza|primavera sound|the town|\bevento|programa[cç][aã]o|em cartaz|agenda cultural|apresenta[cç][aã]o"),
    ("transporte", r"metr[oô]\b|cptm|viaquatro|viamobilidade|trem\b|trens\b|[oô]nibus|sptrans|tr[aâ]nsito|congonhas|guarulhos.{0,30}(voo|aeroporto)|aeroporto|\bvoos?\b|marginal|rodoanel|interdi|bloqueio|bloquead|\bcet\b|rod[ií]zio|greve|paralisa|monotrilho|linha \d"),
    ("tempo", r"chuva|temporal|alagamento|alagad|enchente|granizo|vendaval|ventania|frente fria|calor|frio|tempestade|defesa civil|apag[aã]o|sem (luz|energia)|falta de (luz|energia|[aá]gua)|\benel\b"),
    ("hotel", r"hotel|hot[eé]is|hotelaria|hospedagem|turis(mo|ta)|ocupa[cç][aã]o hoteleira|airbnb|di[aá]ria m[eé]dia|\bresort|hospitalidade"),
    ("cidade", r"inaugur|abre as portas|abrem? (ao p[uú]blico|loja|unidade)|nov[oa] (loja|unidade|restaurante|bar|parque|shopping|caf[eé]|espa[cç]o|museu)|reabre|restaurante|\bbares?\b|gastronom|parque|museu|galeria|shopping|centro hist[oó]rico|calend[aá]rio|feriado|revitaliza"),
]
ASSUNTOS = [(k, re.compile(r, re.I)) for k, r in ASSUNTOS]
# Crime, política, fofoca, dica e texto de opinião não dizem o que está acontecendo na cidade
FORA = re.compile(r"\bmort[eoa]s?\b|\bmorre|\bmorreu|matou|assassin|homic[ií]d|assalt|\broub|furt[oa]|\bpres[oa]s?\b|pris[aã]o|pol[ií]cia|\bpm\b|\bpcc\b|estupr|tiro(s|teio)?\b|facada|corpo (é|e|de)|v[ií]tima|acidente|capota|atropel|tr[aá]fico|golpe|fraude|r[eé]u\b|julgament|stf\b|senado|deputad|vereador|elei[cç]|candidat|bolsonar|\blula\b|tarc[ií]sio.{0,20}(diz|critic|rebat)|hor[oó]scopo|signo|loteria|mega-?sena|quina\b|resultado d|receita de|como fazer|fil[oó]sofo|frase d|vaga(s)? de (emprego|est[aá]gio)|concurso p[uú]blico|sal[aá]rio|inss|\bfgts|imposto|div[oó]rcio|separa[cç][aã]o|namor[oa]|gr[aá]vida|novela|\bbbb\b|big brother|onde assistir|assistir ao vivo|hor[aá]rio e onde|escala[cç][aã]o|\bgols?\b|rebaixa|contrata[cç][aã]o d|zagueiro|atacante|t[eé]cnico d|s[eé]rie [abcd]\b|netflix|prime video|setlist|tabela do|cupom|promo[cç][aã]o de|black friday|dia do (ator|samba)|estuda|pesquisa (revela|aponta|mostra)|opini[aã]o|toffoli|congresso nacional|governo e congresso|cetesb|licita[cç]|desapropri|tatuz|\bpo[cç]o\b|novo trecho|mo[cç][aã]o\b|galp[aã]o log[ií]stico|interdita cl[ií]nica|\bfii\b|pega fogo|inc[eê]ndio", re.I)
# Outro lugar que a lista do monitor não tem
LONGE = re.compile(r"trancoso|alagoas|\((pa|ba|mg|rj|pr|sc|rs|go|ce|pe|df|es|am|mt|ms)\)|gramado|foz do igua|jericoacoara|buenos aires|nova york|londres|lisboa|paris\b|miami|morro de s[aã]o paulo|ribeir[aã]o das neves|minas gerais|\bbh\b|m[eé]xico|jap[aã]o(?! house)|\bchina\b|argentina", re.I)


def assuntos(t):
    return [k for k, r in ASSUNTOS if r.search(t)]


NOMES_DIST = sorted(((F.norm(n), n) for _, n, *_ in A.DIST if F.norm(n) not in A.AMBIGUOS | {"belem", "saude", "socorro", "iguatemi", "limao", "pari", "penha", "perus", "marsilac"} and len(n) > 4), key=lambda x: -len(x[0])) + [(F.norm(x), x) for x in ("Vila Madalena", "Vila Olímpia", "Avenida Paulista", "Faria Lima", "Berrini", "Higienópolis", "Ibirapuera", "Interlagos", "Brooklin")]


def lugar(t):
    """Bairro ou distrito da capital, ou a cidade, quando a manchete diz."""
    n = f" {F.norm(t)} "
    d = next((nome for k, nome in NOMES_DIST if f" {k} " in n), None)
    if d:
        return d
    for m in re.finditer(r" (?:em|de|do|da|no|na) ((?:[a-z]+ ?){1,5})", n):
        ws = m.group(1).split()
        for k in range(len(ws), 0, -1):
            i = A.POR_NOME.get(" ".join(ws[:k]))
            if i and i != A.CAPITAL:
                return A.NOME_MUN[i]
    return ""


DE_SP = [F.norm(x).join("  ") if len(F.norm(x)) <= 3 else F.norm(x) for x in SAO_PAULO] + [F.norm(x) for x in INTERIOR if len(F.norm(x)) > 4]
DE_FORA = [F.norm(x).join("  ") for x in OUTRO_LUGAR]


def aceita(titulo, da_cidade):
    """Assuntos da manchete, ou lista vazia quando ela não fala de algo que acontece em São Paulo."""
    t = f" {F.norm(titulo)} "
    ta = str(titulo or "")
    em_sp = tem(t, DE_SP) or bool(lugar(ta))
    if FORA.search(ta) or LONGE.search(ta) or (tem(t, DE_FORA) and not em_sp) or not (em_sp or da_cidade):
        return []
    return assuntos(ta)


def ler_feed(f):
    nome, url, da_cidade = f
    try:
        bruto = F.ler(url, "Mozilla/5.0 (RadarEventosApe/1.0; +https://github.com)", "latin-1" if "folha.uol" in url else "utf-8")
        bruto = re.sub(r"^[^<]+", "", bruto).replace("\x00", "")
        bruto = re.sub(r'encoding="[^"]+"', 'encoding="utf-8"', bruto, count=1)
        raiz = ET.fromstring(bruto.encode("utf-8"))
    except Exception as e:  # noqa: BLE001 - um jornal fora do ar não derruba os outros
        return nome, None, str(e)[:70]
    out = []
    for it in raiz.iter("item"):
        try:
            pub = parsedate_to_datetime((it.findtext("pubDate") or "").strip())
            pub = pub if pub.tzinfo else pub.replace(tzinfo=timezone(timedelta(hours=-3)))
        except (TypeError, ValueError):
            continue
        out.append((F.txt(it.findtext("title")), (it.findtext("link") or "").strip(), nome, pub, da_cidade))
    return nome, out, None


def main():
    teste = "--teste" in sys.argv
    agora = datetime.now(timezone.utc)
    velho = F.carregar(SAIDA, {"itens": [], "fontes": []})
    limite, vistos = agora - timedelta(days=DIAS), set()
    itens = []
    for x in velho["itens"]:
        if x["p"] >= limite.isoformat()[:19]:
            itens.append(x)
            vistos.add(chave(x["t"]))
    brutos, rel = [], []
    with ThreadPoolExecutor(8) as ex:
        for nome, its, erro in ex.map(ler_feed, FEEDS):
            rel.append({"nome": nome, "lidos": len(its or []), **({"erro": erro} if erro else {})})
            brutos += its or []
    n = len(CONSULTAS)
    ini = int(velho.get("prox") or 0) % n  # reveza guardando onde parou: se o GitHub atrasar ou pular uma rodada, nenhuma busca fica sem vez
    falhas = 0
    for c in (CONSULTAS * 2)[ini:ini + min(POR_RODADA, n)]:
        try:
            for it in buscar(c):
                if it["pub"]:
                    brutos.append((re.sub(r"\s+-\s+[^-]+$", "", it["titulo"]), it["link"], it["fonte"], it["pub"], False))
        except Exception as e:  # noqa: BLE001
            falhas += 1
            print("  busca", c, str(e)[:50])
        time.sleep(1.6)
    rel.append({"nome": "Google Notícias", "lidos": len([b for b in brutos if "news.google" in b[1]]), **({"erro": f"{falhas} buscas falharam"} if falhas else {})})
    novos, corte = 0, agora - timedelta(days=4)
    for t, u, fonte, pub, da_cidade in brutos:
        k = chave(t)
        if len(t) < 12 or fonte in ("Instagram", "Facebook", "YouTube", "TikTok") or not re.match(r"https?://", u) or pub < corte or pub > agora + timedelta(hours=3) or not k or k in vistos:
            continue
        vistos.add(k)
        a = aceita(t, da_cidade)
        if not a:
            continue
        novos += 1
        x = {"t": html.unescape(t)[:200], "u": u, "f": fonte, "p": pub.astimezone(timezone.utc).isoformat()[:19], "d": agora.isoformat()[:19], "a": a[:3]}  # d: quando chegou, para o monitor saber o que é novo
        l = lugar(t)
        if l:
            x["l"] = l
        itens.append(x)
    itens.sort(key=lambda x: x["p"], reverse=True)
    print(f"cidade: {len(brutos)} lidas, {novos} novas, {len(itens)} guardadas; {sum(1 for r in rel if r.get('erro'))} fontes com erro")
    if teste:
        sys.stdout.reconfigure(encoding="utf-8")
        for r in rel:
            print("  ", r)
        for x in itens[:150]:
            print(x["p"][5:16], ",".join(x["a"]).ljust(18), (x.get("l") or "").ljust(18), x["t"][:110], "|", x["f"])
        return
    with open(SAIDA, "w", encoding="utf-8", newline="\n") as f:  # uma notícia por linha: o Git guarda só o que mudou
        f.write('{"geradoEm":' + json.dumps(agora.isoformat(timespec="seconds")) + ',"prox":' + str((ini + POR_RODADA) % n) + ',"fontes":' + json.dumps(rel, ensure_ascii=False) + ',"itens":[\n')
        f.write(",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in itens[:MAX]) + "\n]}\n")


if __name__ == "__main__":
    main()
