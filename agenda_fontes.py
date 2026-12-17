"""Leitores da agenda do estado (usados por agenda.py): um por bilheteria, calendário ou grupo de casas.

Cada leitor recebe (cache, tudo) e devolve eventos com nome, inicio, fim e o que o site informar (local, endereco, cidade, uf, tipo, publico, url).
Fonte nova: escreva a função e inclua em FONTES. Confira antes o robots.txt do site.
"""
import html as H
import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

UA_NAV = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
HOJE = (datetime.now(timezone.utc) - timedelta(hours=3)).date().isoformat()
MESES = {m: i + 1 for i, m in enumerate(["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"])}


def norm(t):
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def txt(s):
    return re.sub(r"\s+", " ", H.unescape(H.unescape(re.sub(r"<[^>]+>", " ", str(s or ""))))).strip()


def pedacos(h):
    return [x for x in (txt(x) for x in re.split(r"<[^>]+>", h)) if x]


def iso(a, m, d):
    try:
        return date(int(a), int(m), int(d)).isoformat()
    except ValueError:
        return None


def com_ano(m, d):
    """Data sem ano: mais de 60 dias no passado é do ano que vem."""
    s = iso(HOJE[:4], m, d)
    return iso(int(HOJE[:4]) + 1, m, d) if s and s < (date.fromisoformat(HOJE) - timedelta(days=60)).isoformat() else s


def ler(url, ua=UA_NAV, cod="utf-8", cab=False):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Language": "pt-BR,pt;q=0.9"})
    with urllib.request.urlopen(req, timeout=30) as r:
        corpo = r.read(8_000_000).decode(cod, "ignore")
        return (corpo, r.headers) if cab else corpo


def carregar(p, padrao):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return padrao


def ev(nome, inicio, fim=None, **k):
    nome = txt(nome)[:140]
    if not inicio or len(nome) < 3 or NAO_EVENTO.search(nome):
        return None
    r = {"nome": nome, "inicio": inicio, "fim": fim if fim and fim >= inicio else inicio}
    r.update({a: (txt(b)[:160] if isinstance(b, str) else b) for a, b in k.items() if b})
    return r


# Passeio de todo dia, estacionamento e brinde não são evento
NAO_EVENTO = re.compile(r"jardim bot[aâ]nico|\bzoo\b|zool[oó]gico|sampa sky|\btour d[oa]\b|city ?tour|foto em grupo|estacionamento|confraterniza[cç]|roda rico|aqu[aá]rio|bondinho|passaporte anual|monopoly experience|voucher|vale[- ]presente|\bteste\b", re.I)


def datas_texto(t):
    """'07, 08, 09 e 13 de Fevereiro de 2027' ou '30 de outubro a 1º de novembro de 2026' -> lista de dias."""
    t = re.sub(r"\b1o\b", "1", norm(str(t or "").replace("º", " ")))
    anos, dias = re.findall(r"\b20\d\d\b", t), []
    if not anos:
        return []
    for m in re.finditer(r"((?:\d{1,2}(?: e | a | ))+)de (jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)[a-z]*(?: de)?(?: (20\d\d))?", t):
        ns = [int(x) for x in re.findall(r"\d{1,2}", m.group(1))]
        if len(ns) == 2 and " a " in m.group(1) and ns[1] > ns[0]:
            ns = list(range(ns[0], ns[1] + 1))
        dias += [d for d in (iso(m.group(3) or anos[-1], MESES[m.group(2)], n) for n in ns) if d]
    dias = sorted(set(dias))
    if len(dias) == 2 and re.search(r"de [a-z]+(?: de 20\d\d)? a \d", t):  # intervalo que atravessa o mês
        a, b = date.fromisoformat(dias[0]), date.fromisoformat(dias[1])
        dias = [(a + timedelta(days=i)).isoformat() for i in range(min((b - a).days, 60) + 1)]
    return dias


def ld(html):
    """Eventos em JSON-LD (schema.org) da página."""
    for b in re.findall(r"<script[^>]*ld\+json[^>]*>([\s\S]*?)</script>", html, re.I):
        try:
            pilha = [json.loads(b, strict=False)]
        except ValueError:
            continue
        while pilha:
            o = pilha.pop()
            if isinstance(o, list):
                pilha += o
            elif isinstance(o, dict):
                tipos = o.get("@type") if isinstance(o.get("@type"), list) else [o.get("@type")]
                if any(str(t).endswith("Event") or t == "Festival" for t in tipos):
                    yield o
                pilha += [v for k, v in o.items() if k in ("@graph", "itemListElement", "item")]


def lugar_ld(o):
    l = o.get("location") or {}
    l = (l[0] if l else {}) if isinstance(l, list) else l
    l = l if isinstance(l, dict) else {"name": str(l)}
    a = l.get("address") or {}
    a = a if isinstance(a, dict) else {"streetAddress": str(a)}
    return {"local": re.split(r" - AVCB| \| | - Alvar", txt(l.get("name")))[0], "endereco": txt(a.get("streetAddress")), "cidade": txt(a.get("addressLocality")), "uf": txt(a.get("addressRegion"))}


def fim_ld(o):
    """Último dia do evento. Show que começa às 22h e acaba às 4h é de um dia só: fim até o meio-dia conta para a véspera."""
    ini, fim = str(o.get("startDate")), str(o.get("endDate"))
    if re.match(r"20\d\d-\d\d-\d\dT(0\d|1[0-2]):", fim) and fim[:10] > ini[:10]:
        return (date.fromisoformat(fim[:10]) - timedelta(days=1)).isoformat()
    return fim[:10]


def paginas(urls, ler_pagina, cache):
    """Lê a página de cada evento uma vez por semana, dentro do limite da rodada. O que já foi lido sai do cache."""
    out, velho = [], (date.fromisoformat(HOJE) - timedelta(days=7)).isoformat()
    for u in dict.fromkeys(urls):
        c = cache.get(u)
        if (not c or c["em"] < velho) and paginas.resta > 0:
            paginas.resta -= 1
            try:
                c = cache[u] = {"em": HOJE, "e": [e for e in ler_pagina(u, ler(u)) if e]}
            except Exception as err:  # noqa: BLE001 - uma página fora do ar não derruba as outras
                print("  página", u[:90], str(err)[:60])
            time.sleep(0.8)
        out += [dict(e) for e in (c or {}).get("e") or []]
    return out


paginas.resta = 0


# ---------- leitores ----------
def visitesp(_, tudo):
    """Calendário da Visite São Paulo (API pública do WordPress): data, local, endereço, tipo, segmento e público."""
    out, p = [], 1
    while p <= (400 if tudo else 8):
        corpo, cab = ler(f"https://visitesaopaulo.com/wp-json/wp/v2/evento?per_page=100&page={p}&orderby=date&order=desc&_fields=link,title,acf", cab=True)
        for e in json.loads(corpo):
            a = e.get("acf") or {}
            ini, fim, pub = (a.get("data_inicio") or "")[:10], (a.get("data_fim") or "")[:10], str(a.get("num_participantes") or "")
            if re.fullmatch(r"\d{4}-\d\d-\d\d", ini):
                out.append(ev(e["title"]["rendered"], ini, fim, local=a.get("local"), endereco=a.get("endereco"), cidade=a.get("cidade") or "São Paulo", tipo=a.get("tipo_evento"),
                              segmento=a.get("segmento"), publico=int(pub) if pub.isdigit() and 0 < int(pub) < 5_000_000 else None, url=e["link"]))
        if p >= int(cab.get("X-WP-TotalPages") or 1):
            break
        p += 1
        time.sleep(0.4)
    return out


BILHETERIA = "https://faro.radar-eventos.workers.dev/publico/bilheteria"  # vitrine da Ticketmaster lida pelo Faro


def ev_ticketmaster(url, nome, descricao, inicio, lugar):
    nome = re.sub(r"\s*\|\s*(venda geral|\d\d/\d\d/\d{4}|s[aã]o paulo)(?=\s*(\||$))", "", txt(nome), flags=re.I).strip(" |")
    dias = datas_texto(descricao) or ([inicio] if re.fullmatch(r"20\d\d-\d\d-\d\d", inicio or "") else [])
    e = ev(nome, dias[0], dias[-1], url=url, **lugar) if dias else None
    if e and (date.fromisoformat(dias[-1]) - date.fromisoformat(dias[0])).days + 1 != len(dias):
        e["dias"] = dias
    return e


def ticketmaster(cache, _):
    """A Ticketmaster recusa os servidores do GitHub (403): quando isso acontece, vale a lista que o Faro lê e publica."""
    try:
        h = ler("https://www.ticketmaster.com.br/")
    except Exception as err:  # noqa: BLE001
        print("  ticketmaster direto:", str(err)[:50])
        d = json.loads(ler(BILHETERIA))
        return [ev_ticketmaster(x["url"], x["nome"], x["descricao"], x.get("inicio"), {"local": re.split(r" - AVCB| \| | - Alvar", x.get("local") or "")[0], **{k: x.get(k) for k in ("endereco", "cidade", "uf")}}) for x in d["eventos"]]

    def pagina(u, p):
        return [ev_ticketmaster(u, o.get("name"), o.get("description"), str(o.get("startDate"))[:10], lugar_ld(o)) for o in ld(p)][:1]
    return paginas(["https://www.ticketmaster.com.br/event/" + s for s in re.findall(r"event/([a-z0-9-]+)", h)], pagina, cache)


def ticket360(cache, _):
    urls = []
    for c in sorted(set(re.findall(r'href="(/cidade/sp/[^"]+)"', ler("https://www.ticket360.com.br/cidades")))) or ["/cidade/sp/sao-paulo"]:
        urls += re.findall(r'https://www\.ticket360\.com\.br/evento/\d+/[^"\\]+', ler("https://www.ticket360.com.br" + c))
        time.sleep(0.6)

    def pagina(u, p):
        return [ev(o.get("name"), str(o.get("startDate"))[:10], fim_ld(o), url=u, **lugar_ld(o)) for o in ld(p) if re.match(r"20\d\d-", str(o.get("startDate")))][:1]
    return paginas([u for u in urls if "confraternizacao" not in u and "estacionamento" not in u], pagina, cache)


CAT_UHUU = {"show-7": "Show", "comedia-27": "Comédia", "espetaculo-25": "Espetáculo", "musical-26": "Musical", "familia-infantil-11": "Infantil", "festa-17": "Festa", "palestra-36": "Palestra", "exposicao-38": "Exposição", "circo-37": "Circo"}


def uhuu(_, __):
    out = []
    for c, tipo in {"": None, **CAT_UHUU}.items():
        pag = "https://uhuu.com/" + ("categoria/" + c if c else "")
        h = ler(pag)
        links = {i: u for u, i in re.findall(r'href="(https://uhuu\.com/evento/[^"]*?-(\d+))"', h)}
        for b in re.findall(r"items: \[\{([\s\S]*?)\}\]", h):
            g = {k: v.replace("\\'", "'") for k, v in re.findall(r"(\w+): '((?:[^'\\]|\\.)*)'", b)}
            if g.get("local_uf") == "SP" and re.fullmatch(r"\d\d/\d\d/\d{4}", g.get("event_date", "")):
                out.append(ev(g.get("item_name"), iso(*g["event_date"].split("/")[::-1]), local={"Vibra": "Vibra São Paulo"}.get(g.get("local_nome"), g.get("local_nome")), cidade=g.get("local_cidade"), uf="SP", hora=g.get("event_hour"), tipo=tipo, url=links.get(g.get("sku")) or pag))
        time.sleep(0.6)
    return out


def clubedoingresso(cache, _):
    h = ler("https://www.clubedoingresso.com/")
    casas = {}  # a vitrine de casas traz o endereço: é o que diz a cidade
    for b in h.split('ItemCarrousel__nome">')[1:]:
        t = pedacos(b[:900])
        fim = next((x for x in t[1:4] if re.search(r"\d.* - [^\d-]{3,30}$", x)), None)
        if fim:
            casas[norm(t[0])] = fim.rsplit(" - ", 1)
    out = []
    for link, b in re.findall(r'<a href="(/evento/[^"]+)"[^>]*>([\s\S]*?)</a>', h):
        t = pedacos(b)
        i = next((i for i, x in enumerate(t) if re.search(r"\d\d/\d\d/20\d\d", x)), 0)
        if i:
            local = t[i + 1] if i + 1 < len(t) else ""
            if norm(local) not in casas:  # o endereço está na página do evento: lê uma vez por casa e guarda por 30 dias
                c = cache.get("casa:" + norm(local))
                if not c and paginas.resta > 0:
                    paginas.resta -= 1
                    try:
                        m = re.search(r'PageEvent__desc">\s*([^<]{5,160}?) - ([^-<,]{3,40}), ([A-Z]{2})\s*<', ler("https://www.clubedoingresso.com" + link))
                        c = cache["casa:" + norm(local)] = {"em": HOJE, "e": [txt(x) for x in m.groups()] if m else []}
                    except Exception as err:  # noqa: BLE001
                        print("  casa", local[:50], str(err)[:50])
                    time.sleep(0.8)
                casas[norm(local)] = (c or {}).get("e") or [None, None]
            end = casas[norm(local)]
            if len(end) > 2 and end[2] != "SP":
                continue
            out.append(ev(t[i - 1], iso(*re.search(r"(\d\d)/(\d\d)/(20\d\d)", t[i]).groups()[::-1]), local=local, endereco=end[0], cidade=end[1], url="https://www.clubedoingresso.com" + link))
    return out


def fastix(_, __):
    out = []
    for link, b in re.findall(r'<a [^>]*href="(/events/[^"]+)"[^>]*>([\s\S]*?)</a>', ler("https://fastix.com.br/")):
        t = pedacos(b)
        c = next((x for x in (re.match(r"(.+?) / (?:SP|S[ãa]o Paulo)$", x) for x in t) if x), None)
        d = next((x for x in (re.match(r"(\d{1,2}) (\w{3}) • (\d\d:\d\d)", x) for x in t) if x), None)
        if c and d and d.group(2).lower() in MESES:
            out.append(ev(t[t.index(c.string) - 1], com_ano(MESES[d.group(2).lower()], d.group(1)), cidade=c.group(1), uf="SP", hora=d.group(3), tipo="Show", url="https://fastix.com.br" + link))
    return out


def corridas(_, __):
    """Corridas de rua de todo o estado (CorridasBR): data sem ano, cidade e nome."""
    h = ler("https://www.corridasbr.com.br/sp/Calendario.asp", cod="latin-1")
    achados = re.findall(r"<td[^>]*>\s*(\d\d)\.(\d\d)\s*(?:</span>)?\s*</td>\s*<td[^>]*><a[^>]*>([^<]+)</a></td>\s*<td[^>]*><a href='(mostracorrida\.asp\?escolha=\d+)[^']*'[^>]*>([^<]+)</a>", h)
    return [ev(n, com_ano(m, d), cidade=c, uf="SP", tipo="Corrida de rua", url="https://www.corridasbr.com.br/sp/" + u) for d, m, c, u, n in achados]


def rodeios(_, __):
    u = "https://www.calendarioderodeios.com.br/2017/05/rodeio-interior-de-sao-paulo.html"
    t, out = txt(re.sub(r"<(script|style)\b[\s\S]*?</\1>", " ", ler(u))), []
    for quando, nome in re.findall(r"(\d{1,2}º?(?: de \w+)? (?:a|e) \d{1,2}º? de \w+ de 20\d\d) — ([^.]{4,90}?)\s?\.", t):
        dias = datas_texto(quando)
        if dias:
            c = re.search(r",? em ([A-ZÀ-Ú][\wÀ-ú' ]+)$", nome)
            out.append(ev(nome[:c.start()] if c else nome, dias[0], dias[-1], cidade=c.group(1) if c else None, uf="SP", tipo="Rodeio", url=u))
    return out


def nfeiras(_, __):
    out = []
    for c, nome in {"sao-paulo": "São Paulo", "campinas": "Campinas", "ribeirao-preto": "Ribeirão Preto", "santos": "Santos", "sao-jose-dos-campos": "São José dos Campos", "sorocaba": "Sorocaba", "bauru": "Bauru",
                    "sao-jose-do-rio-preto": "São José do Rio Preto", "sertaozinho": "Sertãozinho", "guarulhos": "Guarulhos", "piracicaba": "Piracicaba", "holambra": "Holambra"}.items():
        try:
            h = ler(f"https://www.nfeiras.com/{c}/")
        except Exception:  # noqa: BLE001 - cidade sem página no site
            continue
        for a in re.findall(r"<article[\s\S]*?</article>", h):
            n, d = re.search(r'<a href="(https://www\.nfeiras\.com/[^"]+)"[^>]*>([^<]+)</a>', a), re.findall(r'datetime="(20\d\d-\d\d-\d\d)', a)
            if n and d and "online" not in txt(a).lower():
                out.append(ev(n.group(2), d[0], d[-1], cidade=nome, uf="SP", tipo="Feira", url=n.group(1)))
        time.sleep(0.6)
    return out


def eventbrite(_, __):
    out = []
    for c, nome, pags in [("são-paulo", "São Paulo", 3), ("campinas", "Campinas", 1), ("santos", "Santos", 1), ("ribeirão-preto", "Ribeirão Preto", 1), ("são-josé-dos-campos", "São José dos Campos", 1), ("sorocaba", "Sorocaba", 1)]:
        for p in range(1, pags + 1):
            try:
                h = ler(f"https://www.eventbrite.com.br/d/brazil--{urllib.parse.quote(c)}/events/?page={p}")
            except Exception:  # noqa: BLE001
                continue
            for o in ld(h):
                l = lugar_ld(o)
                if norm(l["uf"]) in ("sp", "sao paulo") and "host this event" not in (l["local"] + str(o.get("name"))).lower():
                    from agenda import municipio  # o site põe o bairro no lugar da cidade
                    if not municipio(l["cidade"]):
                        l["endereco"], l["cidade"] = f"{l['endereco']} {l['cidade']}".strip(), nome
                    out.append(ev(o.get("name"), str(o.get("startDate"))[:10], fim_ld(o), url=o.get("url"), **l))
            time.sleep(1)
    return out


def ano_pelo_dia(sem, m, d):
    """'sexta, 17/10' sem ano: o ano em que 17/10 cai numa sexta (deste ano a dois à frente, ou o passado). A página de um show antigo continua no ar."""
    a = int(HOJE[:4])
    for ano in (a, a + 1, a - 1, a + 2):
        s = iso(ano, m, d)
        if s and ["seg", "ter", "qua", "qui", "sex", "sab", "dom"][date.fromisoformat(s).weekday()] == sem:
            return s
    return None


def pagina_nubank(u, h):
    """Página de um show no site do Nubank Parque. O texto varia de show para show; o cabeçalho não: 'TITÃS', 'sábado,', '07/08'
    (um par dia da semana + dd/mm por data, sem ano). Com 'Data:' e o ano por extenso no corpo, vale o corpo."""
    t = pedacos(re.sub(r"<(script|style)[\s\S]*?</\1>", " ", h))
    i = next((i for i, x in enumerate(t) if re.fullmatch(r"datas?:?", norm(x))), None)
    dias = datas_texto(t[i + 1]) if i is not None and i + 1 < len(t) else []
    if not dias:
        dias = sorted({d for a, b in zip(t, t[1:]) if re.fullmatch(r"(seg|ter|qua|qui|sex|sab|dom)[a-z]*( feira)?", norm(a)) and a.strip().endswith(",")
                       for d in [re.fullmatch(r"(\d\d)/(\d\d)", b.strip())] if d for d in [ano_pelo_dia(norm(a)[:3], int(d.group(2)), int(d.group(1)))] if d})
    m = re.search(r"<title>([^<]+)</title>", h)
    if not dias or not m or re.search(r"\s[xX]\s", m.group(1)):  # "PALMEIRAS X RB BRAGANTINO": jogo do time da casa não é evento
        return []
    nome = re.sub(r"\s*[-–|]\s*Nubank Parque\s*$", "", txt(m.group(1)), flags=re.I)
    # o site escreve tudo em maiúsculas ("TITÃS"); o nome vira o do card. shortcut: sigla como "AC/DC" sai "Ac/Dc", o time corrige no card
    e = ev(nome.title() if nome.isupper() else nome, dias[0], dias[-1], local="Nubank Parque", endereco="Av. Francisco Matarazzo, 1705",
           cidade="São Paulo", uf="SP", tipo="Show", url=u)
    if e and (date.fromisoformat(dias[-1]) - date.fromisoformat(dias[0])).days + 1 != len(dias):
        e["dias"] = dias
    return [e]


def nubankparque(cache, _):
    """Agenda oficial do Nubank Parque (pedido de Pedro, 17/12/2026: Titãs no Nubank Parque chegou só por manchete, sem data).
    A venda é na Eventim, que não responde a leitura automática; o site da arena publica cada show num post (robots.txt libera tudo).
    O mapa do site lista os posts com a data da última mudança: só lê o que mudou no último ano."""
    corte = (date.fromisoformat(HOJE) - timedelta(days=365)).isoformat()
    urls = [u for u, m in re.findall(r"<loc>(https://nubankparque\.com/[^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", ler("https://nubankparque.com/post-sitemap.xml")) if m[:10] >= corte]
    return paginas(urls, pagina_nubank, cache)


def casas(_, __):
    """Casas de show e espaços que publicam a própria programação."""
    out = []
    for b in re.findall(r"<li[\s\S]*?</li>", ler("https://bluenotesp.com/")):
        t = pedacos(b)
        i = next((i for i, x in enumerate(t) if re.fullmatch(r"\d\d (?:%s)" % "|".join(MESES), x.lower())), None)
        n = [x for x in t[i + 1:] if not re.match(r"\d{1,2}H", x) and x.lower() != "comprar"] if i is not None else []
        if n:
            out.append(ev(" · ".join(n[:2]), com_ano(MESES[t[i].lower()[3:]], t[i][:2]), local="Blue Note São Paulo", endereco="Avenida Paulista, 2073", cidade="São Paulo", tipo="Show", url="https://bluenotesp.com/"))
    for n, d, m in re.findall(r"<h3[^>]*>([^<]+)</h3>(?:(?!<h3)[\s\S]){0,1200}?<h4[^>]*>\s*(\d{1,2}) de (\w+)", ler("https://btgpactualhall.com.br/")):
        if m.lower()[:3] in MESES:
            out.append(ev(n, com_ano(MESES[m.lower()[:3]], d), local="BTG Pactual Hall", endereco="Rua Bento Branco de Andrade Filho, 722", cidade="São Paulo", tipo="Espetáculo", url="https://btgpactualhall.com.br/"))
    for u, n, resto in re.findall(r'<h3[^>]*><a href="(https://theatromunicipal\.org\.br/eventos/[^"]+)">([^<]+)</a></h3>([\s\S]{0,4000}?)(?=<h3|$)', ler("https://theatromunicipal.org.br/programacao/")):
        d, praca = re.findall(r">(\d\d)/(\d\d)/(20\d\d)<", resto), "praca das artes" in norm(resto)
        if d and "cancelad" not in n.lower():
            out.append(ev(n, iso(*d[0][::-1]), iso(*d[1][::-1]) if len(d) > 1 else None, local="Praça das Artes" if praca else "Theatro Municipal de São Paulo",
                          endereco="Avenida São João, 281" if praca else "Praça Ramos de Azevedo", cidade="São Paulo", tipo="Concerto", url=u))
    for n, a, b in re.findall(r"<p[^>]*>([^<]{4,90})</p>\s*<p[^>]*>(\d\d/\d\d/20\d\d)(?: a (\d\d/\d\d/20\d\d))?", ler("https://santosconventioncenter.com.br/agenda")):
        out.append(ev(n, iso(*a.split("/")[::-1]), iso(*b.split("/")[::-1]) if b else None, local="Santos Convention Center", endereco="Praça Almirante Gago Coutinho, 29", cidade="Santos", uf="SP", tipo="Feira", url="https://santosconventioncenter.com.br/agenda"))
    return out


FONTES = [("visitesp", "Visite São Paulo", visitesp), ("ticketmaster", "Ticketmaster", ticketmaster), ("ticket360", "Ticket360", ticket360), ("uhuu", "Uhuu", uhuu), ("clubedoingresso", "Clube do Ingresso", clubedoingresso),
          ("fastix", "Fastix", fastix), ("eventbrite", "Eventbrite", eventbrite), ("corridas", "CorridasBR", corridas), ("rodeios", "Calendário de Rodeios", rodeios), ("nfeiras", "nFeiras", nfeiras), ("casas", "Programação das casas", casas), ("nubankparque", "Nubank Parque", nubankparque)]
