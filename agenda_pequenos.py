"""Leitores dos eventos pequenos e de empresa da agenda do estado: tecnologia, networking, B2B, congresso, curso presencial, entidades e centros culturais.

Pedido de Pedro (03/12/2026): mapear tudo o que acontece em São Paulo, sem avisar no WhatsApp (ver SILENCIOSAS em agenda.py).
Só entra o que é presencial. Mesmas regras de agenda_fontes.py: página pública que o robots.txt permite ler. Ficaram de fora por não permitirem ou não responderem:
Sympla (robots.txt responde 503), Meetup e GDG (proíbem a busca), Resident Advisor, 10times, AllEvents e Shotgun (recusam leitura automática).
"""
import json
import os
import re
import time
from datetime import date, timedelta

import agenda_fontes as F
from agenda_fontes import HOJE, MESES, com_ano, datas_texto, ev, fim_ld, iso, ld, ler, lugar_ld, norm, pedacos, txt

ONLINE = re.compile(r"\bon-?line\b|\bwebinar|\bwebin[aá]rio|\bead\b|\bao vivo no youtube|\bzoom\b|\btransmiss[aã]o\b|\b[aà] dist[aâ]ncia\b|\bremoto\b|\bvirtual\b", re.I)
LONGO = timedelta(days=200)  # inscrição aberta o ano todo, e-book e loja não são evento com data
NAO = re.compile(r"semana de provas|\b(t[eé]cnico|fiscal) (e|de) (fiscal|base|prova)|processo seletivo|^provas?\b|exame presencial|avalia[cç][aã]o (presencial|substitutiva)|\bpolo unip\b|visita (guiada )?([aà] )?maternidade|free walking tour", re.I)


def presencial(nome, ini, fim, **k):
    """Evento só se for presencial e tiver duração de evento."""
    if not ini or NAO.search(str(nome)) or ONLINE.search(f"{nome} {k.get('local') or ''}") or (fim and fim >= ini and date.fromisoformat(fim) - date.fromisoformat(ini) > LONGO):
        return None
    return ev(nome, ini, fim, **k)


def carga_next(h):
    """Dados que o Next.js embute na página, em pedaços de texto."""
    return "".join(json.loads('"' + m + '"') for m in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', h, re.S))


def objetos(texto, inicio):
    """Objetos JSON que começam com `inicio` dentro de um texto maior."""
    d, p = json.JSONDecoder(), texto.find(inicio)
    while p >= 0:
        try:
            o, n = d.raw_decode(texto[p:p + 60_000])
            yield o
            p += n - 1
        except ValueError:
            pass
        p = texto.find(inicio, p + 1)


def cafebugado(_, __):
    """Café Bugado: agenda da comunidade de tecnologia no Brasil inteiro (meetup, hackathon, conferência)."""
    out = []
    for o in objetos(carga_next(ler("https://eventos.cafebugado.com.br/eventos")), '{"id":"'):
        m = re.fullmatch(r"(\d\d)/(\d\d)/(20\d\d)", str(o.get("data_evento") or ""))
        if m and o.get("estado") == "SP" and norm(o.get("modalidade")) != "online":
            end = txt(o.get("endereco"))
            out.append(presencial(o.get("nome"), iso(*m.groups()[::-1]), None, local=re.split(r"\s+-\s+|,|\s{2}|\s(?=Av\.|Rua |R\. |Avenida |Alameda )", end)[0][:80], endereco=end, cidade=o.get("cidade"), uf="SP", hora=o.get("horario"), tipo="Tecnologia", url=o.get("link")))
    return out


def luma(_, __):
    """Luma: encontros de startup, tecnologia e negócios em destaque em São Paulo."""
    out = []
    for o in ld(ler("https://luma.com/sao-paulo")):
        l, geo = lugar_ld(o), (o.get("location") or {}).get("geo") or {}
        if "Online" in str(o.get("eventAttendanceMode")) or not l["cidade"]:
            continue
        end = l["endereco"] if l["endereco"] != l["local"] else ""
        out.append(presencial(o.get("name"), str(o.get("startDate"))[:10], fim_ld(o), url=o.get("url"), tipo="Networking", pos=[geo.get("latitude"), geo.get("longitude")] if geo.get("latitude") else None, **{**l, "endereco": end}))
    return out


def doity(_, __):
    """Doity: congresso, seminário, curso, corrida e evento de igreja em todo o estado."""
    out = []
    for p in range(1, 30):
        x = carga_next(ler(f"https://doity.com.br/eventos/sao-paulo?page={p}"))
        its = list(objetos(x, '{"Evento":'))
        for o in its:
            e, l = o["Evento"], o.get("Endereco") or {}
            cid = re.match(r"(.+), SP$", e.get("cidade_estado") or "")
            if e.get("tipo_endereco") == 1 and cid:
                out.append(presencial(e.get("nome"), e.get("data_inicio"), e.get("data_termino"), local=re.split(r", em | - ", l.get("local") or "")[0], cidade=txt(cid.group(1)).title() if cid.group(1).isupper() else cid.group(1), uf="SP",
                                      tipo=re.sub(r"s( &.*)?$", "", e.get("categoria") or "") or None, url="https://doity.com.br/" + e["slug"]))
        if not its:
            break
        time.sleep(0.8)
    return out


def even3(cache, tudo):
    """Even3: congresso, jornada acadêmica e curso. O mapa do site lista os eventos futuros do Brasil; cada página é lida uma vez e só fica o que é em São Paulo."""
    urls = []
    for i in range(1, 13):
        us = re.findall(r"<loc>(https://www\.even3\.com\.br/[^<]+-\d+/)</loc>", ler(f"https://www.even3.com.br/sitemap2/eventoindividual-futuros_{i:03}/"))
        urls += us
        if len(us) < 900:
            break
    out, resta, velho = [], 10 ** 5 if tudo else 90, (date.fromisoformat(HOJE) - timedelta(days=26)).isoformat()
    for u in sorted(set(urls), key=lambda u: -int(re.search(r"-(\d+)/$", u).group(1))):  # os mais novos primeiro
        k = "e3:" + u.rstrip("/").split("/")[-1]
        c = cache.get(k)
        if (not c or c["em"] < velho) and resta > 0:
            resta -= 1
            try:
                c = cache[k] = {"em": HOJE, "e": [e for e in (pagina_even3(u, o) for o in ld(ler(u))) if e][:1]}
            except Exception as err:  # noqa: BLE001 - uma página fora do ar não derruba as outras
                print("  even3", u[-60:], str(err)[:50])
            time.sleep(0.35)
        out += [dict(e) for e in (c or {}).get("e") or []]
    return out


def pagina_even3(u, o):
    l = lugar_ld(o)
    if "Online" in str(o.get("eventAttendanceMode")) or norm(l["uf"]) not in ("sp", "sao paulo"):
        return None
    d = [x[0] if x else None for x in (re.findall(r"^20\d\d-\d\d-\d\d", str(o.get(c) or "")) for c in ("startDate", "endDate"))]
    return presencial(o.get("name"), d[0], d[1], url=u, tipo="Congresso" if re.search(r"congresso|simp[oó]sio|jornada|semin[aá]rio|encontro|semana", str(o.get("name")), re.I) else "Curso", **l)


def devevents(_, __):
    """dev.events: conferências de tecnologia no Brasil."""
    out = []
    for o in ld(ler("https://dev.events/SA/BR")):
        l = lugar_ld(o)
        if "Online" not in str(o.get("eventAttendanceMode")):
            out.append(presencial(o.get("name"), str(o.get("startDate"))[:10], str(o.get("endDate"))[:10], cidade=l["cidade"], uf=l["uf"] if norm(l["uf"]) != "brazil" else "", tipo="Tecnologia", url=o.get("url")))
    return [e for e in out if e and norm(e.get("cidade")) == "sao paulo"]


# Entidades que usam o calendário público do WordPress (The Events Calendar). Para incluir outra: confira /wp-json/tribe/events/v1/events no site.
TRIBE = {"secovi.com.br": "Secovi-SP", "italcam.com.br": "Câmara Ítalo-Brasileira", "abrhsp.org.br": "ABRH-SP", "abcomm.org": "ABComm", "fohb.com.br": "FOHB", "sbcbm.org.br": "SBCBM", "museudofutebol.org.br": "Museu do Futebol"}
ROTINA = re.compile(r"visitas? educativ|espa[cç]o dente|visita guiada|reuni[aã]o d[oae]|\bGT\b|comit[eê]", re.I)  # programação de todo dia e reunião interna


def entidades(_, __):
    """Associações, câmaras de comércio e OAB: seminários, encontros e almoços de negócio."""
    out = []
    for h, quem in TRIBE.items():
        try:
            its = json.loads(ler(f"https://{h}/wp-json/tribe/events/v1/events?per_page=50&start_date={HOJE}")).get("events") or []
        except Exception as err:  # noqa: BLE001 - uma entidade fora do ar não derruba as outras
            print("  entidade", h, str(err)[:50])
            continue
        for e in its:
            v, nome = e.get("venue") if isinstance(e.get("venue"), dict) else {}, txt(e.get("title"))
            museu = h == "museudofutebol.org.br"
            cid = txt(v.get("city")) or ("São Paulo" if museu else "")
            if (cid or v.get("address")) and not ROTINA.search(nome):  # sem cidade não dá para saber se é em São Paulo
                out.append(presencial(nome, e["start_date"][:10], e["end_date"][:10], local=quem if museu else v.get("venue"), endereco="Praça Charles Miller" if museu else v.get("address"), cidade=cid, tipo="Cultural" if museu else "Corporativo", url=e.get("url")))
    partes = [("abes", lambda: [presencial(o.get("name"), str(o.get("startDate"))[:10], fim_ld(o), **{**lugar_ld(o), "cidade": "São Paulo"}, tipo="Tecnologia", url=o.get("url") or "https://abes.org.br/eventos/") for o in ld(ler("https://abes.org.br/eventos/"))
                                if re.search(r"s[aã]o paulo", json.dumps(o.get("location"), ensure_ascii=False), re.I) and not ROTINA.search(str(o.get("name")))]),
              ("oab", oabsp), ("aberje", aberje), ("britcham", britcham)]
    for n, f in partes:
        try:
            out += f()
        except Exception as err:  # noqa: BLE001
            print("  entidade", n, str(err)[:60])
    return out


def oabsp():
    out = []
    for b in ler("https://www.oabsp.org.br/eventos").split("ac-event-row'")[1:]:
        a = {k: txt(v) for k, v in re.findall(r'data-(titulo|date|tipo|cidade)="([^"]*)"', b[:1500])}
        l, u = re.search(r"ac-tag-local'>([^<]+)", b), re.search(r"href='(SinopseEvento[^']+)'", b)
        if a.get("cidade") and norm(a["cidade"]) != "online" and l:
            end = re.split(r" - Capital| - S[aã]o Paulo", txt(l.group(1)))[0]
            out.append(presencial(a.get("titulo", "").capitalize() if a.get("titulo", "").isupper() else a.get("titulo"), a.get("date"), None, local="OAB SP" if "da se" in norm(end) else end[:80], endereco=end, cidade=a["cidade"], uf="SP", tipo="Seminário", url="https://www2.oabsp.org.br/asp/cultura/" + u.group(1) if u else "https://www.oabsp.org.br/eventos"))
    return out


def aberje():
    out = []
    for u, b in re.findall(r'<a href="(https://www\.aberje\.com\.br/eventos/[^"]+)">([\s\S]*?)</a>', ler("https://www.aberje.com.br/eventos/")):
        n, l, e, d = (re.search(r, b) for r in (r"<h3>([^<]+)", r"class='topo'>([^<]*)", r"class='local'>([^<]*)", r'class="data">(\d\d)/(\d\d)/(20\d\d)'))
        if n and d and e and "paulo" in norm(e.group(1)) and "Presencial" in b:
            out.append(presencial(n.group(1), iso(*d.groups()[::-1]), None, local=l and l.group(1), endereco=e.group(1), cidade="São Paulo", tipo="Corporativo", url=u))
    return out


def britcham():
    out = []
    for i, n, d in re.findall(r"<a href='\./\?id=(\d+)' class='titulo_evento'>([\s\S]*?)</a>[\s\S]{0,900}?(\d\d/\d\d/20\d\d)", ler("https://www.britcham.com.br/eventos")):
        if "paulo" in norm(n):  # a lista não diz a cidade: só entra quando o título diz
            out.append(presencial(txt(n).split(", com ")[0], iso(*d.split("/")[::-1]), None, cidade="São Paulo", tipo="Corporativo", url="https://www.britcham.com.br/eventos/?id=" + i))
    return out


def cultura(_, __):
    """Centros culturais que publicam a própria programação com data."""
    def ccsp():
        out, ja = [], set()
        for b in ler("https://centrocultural.sp.gov.br/programacao/").split('acp-titulo">')[1:]:
            t, n = pedacos(b[:3500]), re.search(r'href="([^"]+)"[^>]*>([^<]+)', b)
            d = next((x for x in (re.search(r"(\d\d) de (\w+) de (20\d\d)", x) for x in t) if x), None)
            f = next((x for x in (re.search(r"(Diariamente)? ?at[eé] (\d\d)/(\d\d)/(20\d\d)", x) for x in t) if x), None)  # toda semana: a lista repete o evento em cada dia
            if n and d and norm(d.group(2))[:3] in MESES and n.group(1) not in ja:
                if f and f.group(1):  # diário: a lista repete em cada dia, mas é um evento só
                    ja.add(n.group(1))
                out.append(presencial(n.group(2), iso(d.group(3), MESES[norm(d.group(2))[:3]], d.group(1)), iso(f.group(4), f.group(3), f.group(2)) if f and f.group(1) else None, local="Centro Cultural São Paulo", endereco="Rua Vergueiro, 1000", cidade="São Paulo", tipo="Cultural", url=n.group(1)))
        return out

    def ccbb():
        out = []
        for c, n, a, b in re.findall(r">([^<]+)</span>\s*</div>\s*<h4[^>]*>([^<]+)</h4>[\s\S]{0,400}?(\d\d/\d\d/\d\d)(?: a (\d\d/\d\d/\d\d))?", ler("https://ccbb.com.br/sao-paulo/programacao/")):
            i, f = (iso("20" + x[6:], x[3:5], x[:2]) if x else None for x in (a, b))
            out.append(presencial(n, i, f, local="CCBB São Paulo", endereco="Rua Álvares Penteado, 112", cidade="São Paulo", tipo=c, url="https://ccbb.com.br/sao-paulo/programacao/"))
        return out

    def itau():
        out = []
        for o in objetos(ler("https://www.itaucultural.org.br/agenda"), '{"id":'):
            if o.get("startDate") and o.get("title") and not o.get("online") and not re.search(r"confira|agenda de|podcast|curso ead", o["title"], re.I):
                out.append(presencial(o["title"], o["startDate"][:10], str(o.get("endDate") or "")[:10], local="Itaú Cultural", endereco="Avenida Paulista, 149", cidade="São Paulo", tipo="Cultural", url="https://www.itaucultural.org.br/" + str(o.get("slug") or "agenda")))
        return out

    def b32():
        out = []
        for u, q, n in re.findall(r'<a class="b32-img" href="([^"]+)"[\s\S]{0,900}?b32-date">([^<]+)</span>[\s\S]{0,300}?b32-title">([^<]+)', ler("https://teatrob32.com.br/")):
            m = re.search(r"de ([a-zç]+)", q.lower())
            if m and m.group(1)[:3] in MESES:
                ds = [com_ano(MESES[m.group(1)[:3]], x) for x in re.findall(r"\d{1,2}", q)]
                out.append(presencial(n, ds[0], ds[-1], local="Teatro B32", endereco="Avenida Brigadeiro Faria Lima, 3732", cidade="São Paulo", tipo="Espetáculo", url=txt(u)))
        return out

    def jazzb():
        t = pedacos(re.sub(r"<(script|style)\b[\s\S]*?</>", " ", ler("https://jazznosfundos.net/")))
        return [presencial(t[i - 1].title(), d[0], None, local="JazzB", endereco="Rua General Jardim, 43", cidade="São Paulo", tipo="Show", url="https://jazznosfundos.net/") for i, d in ((i, datas_texto(x)) for i, x in enumerate(t) if i and re.fullmatch(r"\d{1,2} de \w+ de 20\d\d", x)) if d]

    tudo = []
    for f in (ccsp, ccbb, itau, b32, jazzb):
        try:
            tudo += f()
        except Exception as err:  # noqa: BLE001 - um centro fora do ar não derruba os outros
            print("  cultura", f.__name__, str(err)[:60])
    return tudo


def zig(_, __):
    """Zig Tickets: shows, festas, festivais e cursos, com endereço completo."""
    d = json.loads(re.search(r"__NEXT_DATA__[^>]*>(.*?)</script>", ler("https://superticket.com.br/"), re.S).group(1))["props"]["pageProps"]["events"]["events"]
    out = []
    for o in d:
        l = o.get("event_location") or {}
        cat = next((c.get("name") for c in o.get("event_categories") or []), None)
        if norm(l.get("state")) == "sp" and not o.get("is_online") and o.get("start_date") and cat != "Eventos Privados":
            out.append(presencial(o.get("name"), o["start_date"][:10], fim_ld({"startDate": o["start_date"], "endDate": o.get("end_date") or ""}), local=l.get("name"), endereco=(l.get("formatted_address") or "").split(" - ")[0], cidade=l.get("city"), uf="SP",
                                  tipo=cat, url="https://zig.tickets/eventos/" + o["slug"]))
    return out


# Unidades do Sesc na capital; as outras levam o nome da cidade (Bauru, Santos, Osasco...)
SESC_CAPITAL = {"14 bis", "24 de maio", "avenida paulista", "belenzinho", "bom retiro", "campo limpo", "carmo", "casa verde", "cinesesc", "consolacao", "florencio de abreu",
                "interlagos", "ipiranga", "itaquera", "parque dom pedro ii", "pinheiros", "pompeia", "santana", "santo amaro", "sao bento", "vila mariana", "centro de pesquisa e formacao"}


def pagina_sesc(u, h):
    """Página pública de uma atividade do Sesc: nome, unidade, tipo e dias."""
    corpo = txt(re.sub(r"<script.*?</script>|<style.*?</style>", " ", h, flags=re.S))
    nome, onde = re.search(r'<meta property="og:title" content="([^"]*)"', h), re.search(r"Home \| ([^|]{2,40}?) \| ([^|]{3,40}?) \|", corpo)
    quando = re.search(r"Datas? e hor\S+rios?(.{0,1500}?)(?:Foto:|Compartilhe|$)", corpo)
    if not nome or not onde or not quando or re.search(r"atividade (on-?line|a dist)", corpo):
        return None
    dias = sorted(d for d in (com_ano(m, d) for d, m in re.findall(r"\b(\d\d)/(\d\d)\b", quando.group(1))) if d)
    if not dias:
        return None
    unidade, tipo = onde.group(1).strip(), onde.group(2).strip()
    if norm(unidade) in SESC_CAPITAL:
        cidade = "São Paulo"
    else:
        cidade = {"rio preto": "São José do Rio Preto", "sao caetano": "São Caetano do Sul", "thermas de presidente prudente": "Presidente Prudente"}.get(norm(unidade), unidade)
    gratis = re.search(r"atividade presencial Gr[aá]tis(?! para)", corpo)  # só o selo do topo: "grátis para até 12 anos" é pago
    return presencial(nome.group(1), dias[0], dias[-1], local=f"Sesc {unidade}", cidade=cidade, uf="SP", tipo=tipo, url=u, segmento="Gratuito" if gratis else None)


# O Sesc responde 403 ao servidor do GitHub: quem roda este leitor é o computador de Pedro (leitor_local.py, decisão de 07/12/2026). Se recusar lá também, parar; não disfarçar.
def sesc(cache, tudo):
    """Sesc São Paulo: atividades de todas as unidades, lidas das páginas listadas no mapa do site (o robots.txt permite; a busca interna recusa robô e não é usada)."""
    ua = "Mozilla/5.0 (RadarEventosApe/1.0; +https://github.com)"
    mapas = re.findall(r"https://www\.sescsp\.org\.br/sesc-eventos-sitemap\d*\.xml", ler("https://www.sescsp.org.br/sitemap_index.xml", ua))
    urls = []
    for m in mapas[-2:]:  # o site ordena pela última mudança: os dois últimos têm o que está sendo publicado
        urls += re.findall(r"<loc>(https://www\.sescsp\.org\.br/programacao/[^<]+)</loc>\s*<lastmod>([^<]+)<", ler(m, ua))
    out, resta, velho = [], 10 ** 5 if tudo else 100, (date.fromisoformat(HOJE) - timedelta(days=14)).isoformat()
    for u, _ in sorted(urls, key=lambda x: x[1], reverse=True):
        k = "sesc:" + u.rstrip("/").split("/")[-1]
        c = cache.get(k)
        if (not c or c["em"] < velho) and resta > 0:
            resta -= 1
            try:
                e = pagina_sesc(u, ler(u, ua))
                c = cache[k] = {"em": HOJE, "e": [e] if e else []}
            except Exception as err:  # noqa: BLE001 - uma página fora do ar não derruba as outras
                print("  sesc", u[-60:], str(err)[:50])
                if getattr(err, "code", 0) in (403, 429):  # o site mandou parar
                    resta = 0
            time.sleep(1)
        out += [dict(e) for e in (c or {}).get("e") or []]
    return out


def sesc_do_arquivo(_, __):
    """O que o computador de Pedro leu do Sesc (estado/sesc.json). Parado há mais de 3 dias vira erro, para aparecer na tela de fontes."""
    d = F.carregar(os.path.join(os.path.dirname(os.path.abspath(__file__)), "estado", "sesc.json"), {})
    if d.get("geradoEm", "") < (date.fromisoformat(HOJE) - timedelta(days=3)).isoformat():
        raise RuntimeError("leitor do computador parado")
    return d["eventos"]


FONTES = [("cafebugado", "Café Bugado", cafebugado), ("luma", "Luma", luma), ("doity", "Doity", doity), ("even3", "Even3", even3), ("devevents", "dev.events", devevents),
          ("entidades", "Entidades e câmaras de comércio", entidades), ("cultura", "Centros culturais", cultura), ("zig", "Zig Tickets", zig), ("sesc", "Sesc São Paulo", sesc_do_arquivo)]

if __name__ == "__main__":  # confere os leitores um a um: python agenda_pequenos.py [id]
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    for fid, _nome, f in FONTES:
        if len(sys.argv) > 1 and fid not in sys.argv[1:] or (len(sys.argv) == 1 and fid == "even3"):
            continue
        try:
            es = [e for e in f({}, False) if e]
        except Exception as erro:  # noqa: BLE001
            print(fid, "FALHOU", erro)
            continue
        print(f"== {fid}: {len(es)}")
        for e in es[:12]:
            print("  ", e["inicio"], e["fim"], "|", e["nome"][:60], "|", e.get("local"), "|", e.get("endereco"), "|", e.get("cidade"), "|", e.get("tipo"), "|", e.get("url", "")[:60])
