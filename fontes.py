"""Vigia das fontes oficiais: agendas de produtoras, casas, pavilhões e autódromo.

A cada ~30 minutos lê cada agenda, extrai os eventos (link + nome) e compara com
o que já tinha visto. Evento novo numa fonte com `alerta=True` vai para o WhatsApp;
os outros ficam só registrados em estado/alertas.json para o Claude revisar no Radar.
Na primeira leitura de cada fonte nada é avisado: ela só guarda a lista inicial.
"""
import html as H
import json
import os
import re
import ssl
import unicodedata
import urllib.request
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0 Safari/537.36")

# Locais grandes de SP: em tiqueteiras gerais, só conta evento que cite um deles
LOCAIS_SP = [
    "allianz parque", "allianz-parque", "morumbis", "morumbi", "nubank parque", "nubank-parque",
    "pacaembu", "neo quimica", "neo-quimica", "interlagos", "anhembi", "sao paulo expo",
    "sao-paulo-expo", "expo center norte", "expo-center-norte", "espaco unimed", "espaco-unimed",
    "vibra sao paulo", "vibra-sao-paulo", "arena sao paulo", "arena-sao-paulo", "sambodromo",
]

# tipo "links": pega <a href> que casa com `padrao`; o nome é o texto do link (ou o slug)
FONTES = [
    {"id": "livenation", "nome": "Live Nation Brasil", "url": "https://www.livenation.com.br/",
     "padrao": r"ticketmaster\.com\.br/event/[a-z0-9-]+", "alerta": True},
    {"id": "move", "nome": "Move Concerts", "url": "https://moveconcerts.com/pt/agenda/",
     "padrao": r"livepass\.com\.br/event/[a-z0-9-]+", "alerta": True, "so_sp": True},
    {"id": "expocenternorte", "nome": "Expo Center Norte", "url": "https://www.expocenternorte.com.br/eventos",
     "padrao": r"/eventos/[a-z0-9-]{4,}", "alerta": True},
    {"id": "promagno", "nome": "Pro Magno Centro de Eventos", "url": "https://www.promagno.com.br/centro-de-eventos/agenda/",
     "padrao": r"promagno\.com\.br/evento/[a-z0-9-]+", "alerta": True, "ignorar": r"evento-(?:corporativo|social)-privado"},
    {"id": "interlagos", "nome": "Autódromo de Interlagos (agenda oficial)", "url": "https://prefeitura.sp.gov.br/web/autodromodeinterlagos/agenda",
     "tipo": "interlagos_agenda", "alerta": True, "pc": "interlagos.json",  # 403 no GitHub: lida pelo leitor_local.py no PC de Pedro
     "ignorar": r"track day|escola de pilotagem|cl[ií]nica|curso|treino livre|alpie|2drive"},
    {"id": "saopauloexpo", "nome": "São Paulo Expo", "url": "https://saopauloexpo.com.br/pt/agenda-de-eventos/",
     "tipo": "jsonld_evento", "alerta": True},
    # Calendário de eventos da Visite São Paulo (convention bureau): vem pela API do WordPress, já com data, local e tipo.
    # Só registro (alerta=False): o Claude revisa e leva ao Radar o que mexer na demanda.
    {"id": "visitesp", "nome": "Visite São Paulo (calendário de eventos)", "url": "https://visitesaopaulo.com/calendario-eventos/",
     "api": "https://visitesaopaulo.com/wp-json/wp/v2/evento?per_page=100&orderby=date&order=desc&_fields=id,slug,link,title,date,acf",
     "tipo": "wp_evento", "alerta": False},
    {"id": "suhai", "nome": "Suhai Music Hall", "url": "https://www.suhaimusichall.com.br/",
     "padrao": r"suhaimusichall\.com\.br/evento/[a-z0-9-]+", "alerta": False},
    {"id": "tokiomarine", "nome": "Tokio Marine Hall", "url": "https://www.tokiomarinehall.com.br/",
     "padrao": r"ticketmaster\.com\.br/event/[A-Za-z0-9_-]+", "alerta": False},
    {"id": "ticket360", "nome": "Ticket360", "url": "https://www.ticket360.com.br/",
     "padrao": r"/evento/\d+/[a-z0-9-]+", "alerta": False, "so_sp": True},
    {"id": "uhuu-sp", "nome": "Uhuu (São Paulo)", "url": "https://www.uhuu.com/",
     "padrao": r"uhuu\.com/evento/sp/sao-paulo/[a-z0-9-]+", "alerta": False, "so_sp": True},
    {"id": "clubedoingresso", "nome": "Clube do Ingresso", "url": "https://www.clubedoingresso.com/",
     "padrao": r"/evento/[a-z0-9-]+", "alerta": False, "so_sp": True},
]


def _norm(t):
    t = unicodedata.normalize("NFD", t or "")
    return "".join(c for c in t if unicodedata.category(c) != "Mn").lower()


def _ler(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "pt-BR,pt;q=0.9"})
    with urllib.request.urlopen(req, timeout=25, context=ssl.create_default_context()) as r:
        return r.read(4_000_000).decode("utf-8", "ignore")


def _texto(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", H.unescape(s)).strip()


def _abs(base, href):
    href = H.unescape(href).split("?")[0].split("#")[0]
    if href.startswith("//"):
        return "https:" + href
    if href.startswith("/"):
        m = re.match(r"https?://[^/]+", base)
        return (m.group(0) if m else "") + href
    return href


def _slug_nome(link):
    s = link.rstrip("/").split("/")[-1]
    s = re.sub(r"^ingressos-para-", "", s)
    s = re.sub(r"[-_]+", " ", s)
    s = re.sub(r"\b\d{5,}\b", "", s).strip()
    return s[:1].upper() + s[1:]


def extrair_links(f, html):
    itens = {}
    for href, inner in re.findall(r'<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', html, re.S | re.I):
        link = _abs(f["url"], href)
        if not re.search(f["padrao"], link):
            continue
        if f.get("ignorar") and re.search(f["ignorar"], link + " " + inner, re.I):
            continue
        nome = _texto(inner)
        nome = re.sub(r"\s*(GARANTA J[ÁA] SEU INGRESSO|SAIBA MAIS|COMPRE AGORA|Vendas? [Dd]ispon[íi]veis)\s*", " ", nome).strip()
        if len(nome) > 90:
            nome = nome[:90].rsplit(" ", 1)[0] + "…"
        if len(nome) < 3 or nome.lower() in ("comprar", "ingressos", "saiba mais", "ver mais", "comprar ingresso", "mais informações", "tickets", "ingresso"):
            nome = _slug_nome(link)
        chave = re.sub(r"https?://(www\.)?", "", link).rstrip("/").lower()
        if chave not in itens or len(nome) > len(itens[chave]["nome"]):
            itens[chave] = {"chave": chave, "nome": nome[:140], "link": link, "contexto": _texto(inner)[:200]}
    return list(itens.values())


def extrair_texto_datas(f, html):
    corpo = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    linhas = [l for l in (_texto(x) for x in re.split(r"<(?:br|/p|/div|/li|/h\d|/a|/span|/td)[^>]*>", corpo, flags=re.I)) if l]
    itens, anterior = {}, None
    dt = r"\d{2}/\d{2}/\d{2,4}"
    for l in linhas:
        m = re.search(rf"({dt})(?:\s*(?:a|até|-|–|to)\s*({dt}))?", l)
        if m:
            nome = l[:m.start()].strip(" :-–|") or (anterior or "")
            if 3 <= len(nome) <= 120 and not re.fullmatch(r"[\d/ :-]+", nome):
                if f.get("ignorar") and re.search(f["ignorar"], nome, re.I):
                    anterior = None
                    continue
                datas = m.group(1) + (" a " + m.group(2) if m.group(2) else "")
                chave = _norm(nome) + "|" + m.group(1)
                itens[chave] = {"chave": chave, "nome": f"{nome} ({datas})", "link": f["url"], "contexto": l[:200]}
            anterior = None
        elif len(l) <= 120:
            anterior = l
    return list(itens.values())


class _AgendaInterlagos(HTMLParser):
    def __init__(self):
        super().__init__()
        self.nivel = 0
        self.bloco = None
        self.campos = []
        self.blocos = []

    def handle_starttag(self, tag, attrs):
        if tag != "div":
            return
        self.nivel += 1
        classes = dict(attrs).get("class", "").split()
        if self.bloco is None and "agenda-evento" in classes:
            self.bloco = {"nivel": self.nivel, "titulo": [], "inicial": [], "final": []}
        if self.bloco is not None:
            for classe, campo in (("agenda-evento-titulo", "titulo"), ("agenda-evento-data-inicial", "inicial"), ("agenda-evento-data-final", "final")):
                if classe in classes:
                    self.campos.append((self.nivel, campo))

    def handle_data(self, data):
        if self.bloco is not None and self.campos:
            self.bloco[self.campos[-1][1]].append(data)

    def handle_endtag(self, tag):
        if tag != "div":
            return
        self.campos = [(nivel, campo) for nivel, campo in self.campos if nivel < self.nivel]
        if self.bloco is not None and self.bloco["nivel"] == self.nivel:
            self.blocos.append(self.bloco)
            self.bloco = None
        self.nivel -= 1


def _data_iso(valor):
    if not isinstance(valor, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor[:10]):
        return None
    try:
        return date.fromisoformat(valor[:10]).isoformat()
    except ValueError:
        return None


def _data_interlagos(valor):
    if not re.fullmatch(r"\d{2}/\d{2}/(?:\d{4}|\d{2})", valor):
        return None
    dia, mes, ano = valor.split("/")
    return _data_iso(f"{('20' + ano) if len(ano) == 2 else ano}-{mes}-{dia}")


def extrair_interlagos_agenda(f, html):
    pagina = _AgendaInterlagos()
    pagina.feed(html)
    pagina.close()
    if not pagina.blocos:
        return extrair_texto_datas(f, html)
    itens = {}
    for bloco in pagina.blocos:
        nome, inicial, final = (_texto(" ".join(bloco[campo])) for campo in ("titulo", "inicial", "final"))
        if not 3 <= len(nome) <= 120 or (f.get("ignorar") and re.search(f["ignorar"], nome, re.I)):
            continue
        inicio = _data_interlagos(inicial)
        if not inicio:
            continue
        fim = _data_interlagos(final) or inicio
        if fim < inicio:
            fim = inicio
        chave = _norm(nome) + "|" + inicial
        datas = inicial + (" a " + final if final else "")
        itens[chave] = {"chave": chave, "nome": f"{nome} ({datas})", "link": f["url"], "contexto": f"{nome} {datas}"[:200],
                        "evento": {"nome": nome, "inicio": inicio, "fim": fim, "local": "Autódromo de Interlagos", "tipo": ""}}
    return list(itens.values())


def _eventos_jsonld(obj):
    if isinstance(obj, list):
        for item in obj:
            yield from _eventos_jsonld(item)
    elif isinstance(obj, dict):
        tipos = obj.get("@type", [])
        if isinstance(tipos, str):
            tipos = [tipos]
        if isinstance(tipos, list) and any(isinstance(t, str) and t.endswith("Event") for t in tipos):
            yield obj
        yield from _eventos_jsonld(obj.get("@graph"))


def extrair_jsonld_evento(f, html):
    hoje = datetime.now(timezone.utc).date().isoformat()
    itens = {}
    for attrs, conteudo in re.findall(r"<script\b([^>]*)>(.*?)</script\s*>", html, re.S | re.I):
        if not re.search(r'''\btype\s*=\s*(["'])application/ld\+json\1''', attrs, re.I):
            continue
        try:
            obj = json.loads(conteudo)
        except (ValueError, TypeError):
            continue
        for e in _eventos_jsonld(obj):
            nome = _texto(e.get("name"))[:140] if isinstance(e.get("name"), str) else ""
            inicio = _data_iso(e.get("startDate"))
            if not nome or not inicio:
                continue
            fim = _data_iso(e.get("endDate")) or inicio
            if fim < inicio:
                fim = inicio
            if fim < hoje:
                continue
            local = e.get("location")
            local = _texto(local.get("name")) if isinstance(local, dict) and isinstance(local.get("name"), str) else ""
            local = "São Paulo Expo" + (" · " + local if local else "")
            link = urljoin(f["url"], e["url"]) if isinstance(e.get("url"), str) and e["url"] else f["url"]
            chave = f["id"] + "|" + _norm(nome) + "|" + inicio
            itens[chave] = {"chave": chave, "nome": nome, "link": link, "contexto": local[:200],
                            "evento": {"nome": nome, "inicio": inicio, "fim": fim, "local": local, "tipo": ""}}
    return list(itens.values())


# Tipos da Visite SP que não mexem na demanda de hotel (reunião, workshop...)
VISITESP_IGNORAR_TIPO = {"reuniao", "workshop", "encontro", "seminario", "premio", "outros"}


def extrair_wp_evento(f):
    """Lê os 100 eventos publicados mais recentemente e fica com os que ainda vão acontecer.

    Shows só contam em locais grandes de SP (LOCAIS_SP); feiras, congressos, festivais e esportes contam em qualquer lugar.
    shortcut: só a página 1 da API (100 mais novos); se o site passar de 100 publicações entre duas leituras, paginar.
    """
    hoje = datetime.now(timezone.utc).date().isoformat()
    itens = {}
    for e in json.loads(_ler(f["api"])):
        a = e.get("acf") or {}
        ini = a.get("data_inicio") or ""
        fim = a.get("data_fim") or ini
        if fim < ini:  # o site tem datas finais com o ano errado
            fim = ini
        if not ini or fim < hoje:
            continue
        tipo = _norm(a.get("tipo_evento"))
        local = a.get("local") or ""
        if tipo in VISITESP_IGNORAR_TIPO:
            continue
        if tipo == "show" and not any(l in _norm(local) for l in LOCAIS_SP):
            continue
        d = lambda s: f"{s[8:10]}/{s[5:7]}"  # noqa: E731
        datas = d(ini) + (f" a {d(fim)}" if fim != ini else "")
        nome = f"{_texto(e['title']['rendered'])} ({datas}) · {_texto(local)}"
        chave = "visitesp:" + e["slug"]
        # Campos estruturados vão junto no alerta: o Worker do Radar cria o card "A confirmar" sem interpretar texto.
        evento = {"nome": _texto(e["title"]["rendered"])[:140], "inicio": ini[:10], "fim": fim[:10],
                  "local": _texto(local)[:140], "tipo": a.get("tipo_evento") or ""}
        if str(a.get("num_participantes") or "").isdigit() and int(a["num_participantes"]) > 0:
            evento["participantes"] = int(a["num_participantes"])
        itens[chave] = {"chave": chave, "nome": nome[:140], "link": e["link"], "evento": evento,
                        "contexto": " · ".join(x for x in (a.get("tipo_evento"), a.get("segmento"), a.get("promotor")) if x)[:200]}
    return list(itens.values())


def do_pc(f, agora=None):
    """Itens que o leitor_local.py leu no PC de Pedro. Parado há mais de 3 dias vira erro, para aparecer no relatório de fontes."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "estado", f["pc"]), encoding="utf-8") as fh:
        d = json.load(fh)
    agora = agora or datetime.now(timezone.utc)
    if (agora - datetime.fromisoformat(d["geradoEm"])).days > 3:
        raise RuntimeError(f"leitor do PC parado desde {d['geradoEm'][:10]}")
    return d["itens"]


def checar(estado_path, alertas, agora_iso, dry=False):
    """Lê as fontes. Devolve (novos_para_alerta, novos_registro, relatorio)."""
    estado = {}
    if os.path.exists(estado_path):
        with open(estado_path, encoding="utf-8") as fh:
            estado = json.load(fh)
    novos_alerta, novos_reg, rel = [], [], []
    vistos_grupo = {}
    for f in FONTES:
        try:
            if f.get("pc"):
                itens = do_pc(f)
            elif f.get("tipo") == "wp_evento":
                itens = extrair_wp_evento(f)
            else:
                html = _ler(f["url"])
                extrator = {"texto_datas": extrair_texto_datas, "interlagos_agenda": extrair_interlagos_agenda,
                            "jsonld_evento": extrair_jsonld_evento}.get(f.get("tipo"), extrair_links)
                itens = extrator(f, html)
        except Exception as e:  # noqa: BLE001
            rel.append({"fonte": f["id"], "erro": str(e)[:160]})
            continue
        if f.get("so_sp"):
            itens = [i for i in itens if any(l in _norm(i["link"] + " " + i["nome"] + " " + i["contexto"]) for l in LOCAIS_SP)]
        rel.append({"fonte": f["id"], "itens": len(itens), "amostra": [i["nome"] for i in itens[:12]]})
        g = f.get("grupo", f["id"])
        base = estado.get(g)
        conhecidos = set(base or []) | vistos_grupo.get(g, set())
        primeira = base is None
        for i in itens:
            if i["chave"] in conhecidos:
                continue
            conhecidos.add(i["chave"])
            if primeira:
                continue
            reg = {"id": ("fonte:" + i["chave"])[:120], "titulo": f"{f['nome']}: {i['nome']}", "fonte": f["nome"],
                   "link": i["link"], "publicado": agora_iso, "prioridade": "FONTE" if f["alerta"] else "REGISTRO",
                   "rotulo": "🆕 Nova data em fonte oficial" if f["alerta"] else "Registro (sem aviso)",
                   "busca": "fonte oficial: " + f["id"], "detectadoEm": agora_iso}
            if i.get("evento"):
                reg["evento"] = i["evento"]
            (novos_alerta if f["alerta"] else novos_reg).append(reg)
        vistos_grupo[g] = conhecidos
        estado[g] = sorted(conhecidos)[-3000:]
    if not dry:
        with open(estado_path, "w", encoding="utf-8") as fh:
            json.dump(estado, fh, ensure_ascii=False, indent=0)
    return novos_alerta, novos_reg, rel
