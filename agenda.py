"""Agenda do estado de São Paulo: lê bilheterias, calendários e casas de evento e guarda tudo em estado/agenda.json.

Roda a cada 3 horas (.github/workflows/agenda.yml). Só usa páginas públicas que o robots.txt do site permite ler.
Cada evento sai com município, distrito (na capital) e coordenada, para o mapa "Regiões" do Faro (leitores em agenda_fontes.py).
Evento novo e grande entra em estado/agenda_novos.json: o monitor avisa no WhatsApp na execução seguinte.

  python agenda.py                   rodada normal
  python agenda.py --tudo            lê o calendário inteiro da Visite São Paulo e todas as páginas de evento (primeira carga)
  python agenda.py --passado X.json  grava também os eventos que já aconteceram em X.json (usado no computador, com --tudo)
"""
import json
import os
import re
import socket
import sys
import time
import urllib.parse
from datetime import date, datetime, timedelta, timezone

import agenda_fontes as F
import agenda_pequenos as P
from agenda_fontes import HOJE, carregar, norm

AQUI = os.path.dirname(os.path.abspath(__file__))
E = lambda n: os.path.join(AQUI, "estado", n)  # noqa: E731
AGENDA, LUGARES, PAGINAS, NOVOS = E("agenda.json"), E("lugares.json"), E("agenda_paginas.json"), E("agenda_novos.json")
UA = "FaroRadar/1.0 (agenda de eventos do estado de Sao Paulo)"
MAX_PAGINAS, MAX_GEO = 70, 90  # por rodada: o resto fica para a próxima
FONTES = F.FONTES + P.FONTES
SILENCIOSAS = {fid for fid, *_ in P.FONTES}  # eventos pequenos, de empresa e de tecnologia: entram no mapa e na agenda do Faro, nunca no WhatsApp (pedido de Pedro, 03/12/2026)
PUBLICO_GRANDE = 3000
# Casas e recintos que enchem: evento novo aqui vai para o WhatsApp
GRANDES = ["allianz", "nubank parque", "morumbi", "pacaembu", "neo quimica", "interlagos", "anhembi", "sambodromo", "sao paulo expo",
           "expo center norte", "transamerica expo", "espaco unimed", "vibra", "suhai", "tokio marine hall", "ginasio do ibirapuera", "parque ibirapuera",
           "arena sao paulo", "parque do peao", "santos convention", "vila belmiro", "brinco de ouro", "moises lucarelli", "expo dom pedro", "royal palm hall",
           "arena eurobike", "arena barueri", "caninde", "memorial da america latina", "terra sp", "komplexo tempo", "centro de exposicoes",
           "recinto de exposicoes", "arena texas", "varanda estaiada"]


def salvar(p, obj, linhas=False):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        if linhas:  # um evento por linha: o Git guarda só o que mudou
            f.write('{"geradoEm":' + json.dumps(obj["geradoEm"]) + ',"fontes":' + json.dumps(obj["fontes"], ensure_ascii=False) + ',"eventos":[\n')
            f.write(",\n".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in obj["eventos"]) + "\n]}\n")
        else:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True, indent=0)


# ---------- lugar: município, distrito e coordenada ----------
def _malha(nome):
    out = []
    for f in carregar(os.path.join(AQUI, "geo", nome), {"features": []})["features"]:
        g = f["geometry"]
        polis = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        xs, ys = [p[0] for a in polis for p in a[0]], [p[1] for a in polis for p in a[0]]
        out.append((f["properties"]["id"], f["properties"]["nome"], polis, (min(xs), min(ys), max(xs), max(ys))))
    return out


MUN, DIST = _malha("municipios-sp.json"), _malha("distritos-capital.json")
NOME_MUN = {i: n for i, n, *_ in MUN}
POR_NOME = {norm(n): i for i, n, *_ in MUN}
CENTRO = {i: ((b[1] + b[3]) / 2, (b[0] + b[2]) / 2) for i, _, _, b in MUN}
CAPITAL = "3550308"
FORA = set("rio de janeiro|brasilia|belo horizonte|curitiba|porto alegre|salvador|recife|fortaleza|goiania|florianopolis|manaus|belem|natal|vitoria|campo grande|cuiaba|joao pessoa|maceio|aracaju|teresina|sao luis|palmas|porto velho|boa vista|macapa|rio branco|niteroi|joinville|balneario camboriu|uberlandia|londrina|maringa".split("|"))
# nome de distrito que também é palavra comum ou rua: não serve para adivinhar o lugar pelo texto
AMBIGUOS = {"se", "republica", "consolacao", "liberdade", "bras", "campo limpo", "santa cecilia"}


def municipio(nome):
    n = norm(nome)
    n = n if n == "sao paulo" else re.sub(r" (sp|sao paulo)$", "", n)
    return POR_NOME.get(n) or POR_NOME.get({"embu": "embu das artes", "mogi": "mogi das cruzes", "sao paolo": "sao paulo"}.get(n, ""))


def cidade_no_texto(t):
    n = f" {norm(t)} "
    achados = [c for c in POR_NOME if len(c) > 4 and c != "sao paulo" and f" {c} " in n]
    return NOME_MUN[POR_NOME[max(achados, key=len)]] if achados else None


def dentro(malha, lat, lng):
    for i, _, polis, (x0, y0, x1, y1) in malha:
        if not (x0 <= lng <= x1 and y0 <= lat <= y1):
            continue
        for aneis in polis:
            s = False
            for anel in aneis:  # par-ímpar: o buraco inverte
                j = len(anel) - 1
                for k in range(len(anel)):
                    (xi, yi), (xj, yj) = anel[k], anel[j]
                    if (yi > lat) != (yj > lat) and lng < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                        s = not s
                    j = k
            if s:
                return i
    return None


def rua(endereco):
    """Tira do endereço o que atrapalha a busca (complemento, bairro, CEP): fica 'Alameda Lorena 1501'."""
    e = re.sub(r"\b\d{5}-?\d{3}\b|\(.*?\)", " ", str(endereco or "")).strip()
    # o nome do lugar às vezes vem colado antes ("Avenue Rua Maria Carolina, 624"): a busca começa onde começa a rua
    m = re.search(r"(?<!\w)((?:r\.|rua|av\.?|avenida|al\.?|alameda|pra[çc]a|p[çc]a\.?|rod\.?|rodovia|largo|estrada|travessa|viaduto|via)\s[^,\d-]*)[ ,nº°.-]*(\d{1,2}\.\d{3}|\d{1,5})?", e, re.I)
    if not m:
        return re.sub(r"\s+", " ", e)[:90]
    tipo = re.sub(r"^r\.\s*", "Rua ", re.sub(r"^av\.?\s", "Avenida ", re.sub(r"^al\.?\s", "Alameda ", m.group(1), flags=re.I), flags=re.I), flags=re.I)
    return re.sub(r"\s+", " ", f"{tipo.strip()} {(m.group(2) or '').replace('.', '')}").strip()


def nominatim(q):
    time.sleep(1.1)  # regra do serviço: no máximo 1 consulta por segundo
    u = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"q": q, "format": "jsonv2", "limit": 1, "countrycodes": "br", "addressdetails": 1, "viewbox": "-53.2,-19.7,-44.1,-25.4", "bounded": 1})
    r = json.loads(F.ler(u, UA))
    if not r:
        return None
    a = r[0].get("address") or {}
    return float(r[0]["lat"]), float(r[0]["lon"]), a.get("suburb") or a.get("neighbourhood") or a.get("quarter") or ""


def chave_lugar(e):
    return (norm(e.get("local")) or norm(rua(e.get("endereco")))) + "|" + norm(e.get("cidade"))


def _aprox(e, mun):
    """Sem endereço achado: no interior fica o centro da cidade; na capital, o distrito escrito no texto, se houver."""
    for c in ("d", "b", "lat", "lng"):
        e.pop(c, None)
    e.update(m=mun, aprox=1)
    if mun != CAPITAL:
        e.update(lat=round(CENTRO[mun][0], 4), lng=round(CENTRO[mun][1], 4))
        return True
    t = f" {norm((e.get('endereco') or '') + ' ' + (e.get('local') or ''))} "
    d = next((i for i, n, *_ in sorted(DIST, key=lambda x: -len(x[1])) if norm(n) not in AMBIGUOS and f" {norm(n)} " in t), None)
    if d:
        e["d"] = d
    return True


def localizar(e, lugares, orcamento):
    """Põe m (município), d (distrito), lat, lng e b (bairro) no evento. Devolve False quando não é do estado de São Paulo."""
    if e.get("uf") and norm(e["uf"]) not in ("sp", "sao paulo"):
        return False
    k, mun = chave_lugar(e), municipio(e.get("cidade"))
    if not mun and norm(e.get("cidade")) in FORA:
        return False
    if not e.get("cidade") and not e.get("endereco"):
        return False  # só o nome da casa, sem cidade: o mapa chutaria ("Audio" caiu em Araras)
    pos = e.pop("pos", None)  # a própria fonte deu a coordenada
    if pos and k not in lugares and not k.startswith("|"):
        lugares[k] = {"lat": round(float(pos[0]), 5), "lng": round(float(pos[1]), 5), "b": ""}
    falhou_antes = "x" in lugares.get(k, {}) and lugares[k].get("v") != 2  # falha gravada antes de a leitura da rua melhorar (07/12/2026): tenta mais uma vez
    if (k not in lugares or falhou_antes) and not k.startswith("|") and orcamento[0] > 0:
        cid, achou = (e["cidade"] if mun else f"{e.get('cidade') or ''}, São Paulo".strip(", ")), None  # alguns sites põem o bairro no lugar da cidade
        r = rua(e.get("endereco"))
        for q in dict.fromkeys(x for x in (r and f"{r}, {cid}", e.get("local") and f"{e['local']}, {cid}", r and f"{re.sub(r' [0-9]+$', '', r)}, {cid}") if x):
            orcamento[0] -= 1
            try:
                achou = nominatim(q)
            except Exception as err:  # noqa: BLE001 - serviço fora do ar ou no limite: para nesta rodada e tenta na próxima
                print("  geo", q[:60], str(err)[:50])
                orcamento[0] = 0
                return bool(mun) and _aprox(e, mun)
            m = achou and dentro(MUN, achou[0], achou[1])
            if m and (not mun or m == mun):
                break
            achou = None
        lugares[k] = {"lat": round(achou[0], 5), "lng": round(achou[1], 5), "b": achou[2]} if achou else {"x": HOJE, "v": 2}
    l = lugares.get(k) or {}
    m = dentro(MUN, l["lat"], l["lng"]) if "lat" in l else None
    if not m:
        return bool(mun) and _aprox(e, mun)
    e.pop("aprox", None)
    e.update(m=m, lat=l["lat"], lng=l["lng"], cidade=NOME_MUN[m])
    for c, v in (("d", dentro(DIST, l["lat"], l["lng"]) if m == CAPITAL else None), ("b", l.get("b"))):
        if v:
            e[c] = v
    return True


# ---------- juntar, comparar e guardar ----------
PARADAS = set("show shows sao paulo em no na de do da dos das e o a os as com ao vivo turne tour brasil brazil the festival festa sp 2026 2027 2028 apresenta especial".split())


def palavras(n):
    return {w for w in norm(n).split() if w not in PARADAS and len(w) > 1}


def mesmo(a, b):
    """Mesmo evento em dois sites: mesma cidade, datas que se tocam e nome parecido (ou um nome contido no outro)."""
    if a["inicio"] > b["fim"] or b["inicio"] > a["fim"] or (a.get("m") and b.get("m") and a["m"] != b["m"]):
        return False
    x, y = palavras(a["nome"]), palavras(b["nome"])
    if not x or not y:
        return norm(a["nome"]) == norm(b["nome"])
    c = len(x & y)
    return c / len(x | y) >= 0.5 or (c == min(len(x), len(y)) and (c >= 2 or max(map(len, x & y)) >= 6))


def juntar(lista):
    por_dia, out = {}, []
    for e in lista:
        fs = e.pop("fontes", None) or [e["fonte"]]
        igual = next((o for o in por_dia.get(e["inicio"], []) if mesmo(o, e)), None)
        if igual:  # o primeiro manda; o segundo completa, e corrige o lugar quando o primeiro só tinha o centro da cidade
            melhor = igual.get("aprox") and not e.get("aprox")
            for k, v in e.items():
                if k not in igual or (k == "publico" and v > igual[k]) or (melhor and k in ("lat", "lng", "d", "b", "local", "endereco")):
                    igual[k] = v
            if melhor:
                igual.pop("aprox", None)
            igual["fontes"] = sorted(set(igual["fontes"]) | set(fs))
            continue
        e["fontes"] = sorted(fs)
        out.append(e)
        por_dia.setdefault(e["inicio"], []).append(e)
    return out


def temporadas(lista):
    """Mesmo nome no mesmo local em 6 datas ou mais (museu, temporada de teatro): vira um evento só, com a lista de dias."""
    g = {}
    for e in lista:
        g.setdefault((norm(re.sub(r"\d{1,2}[/.-]\d{1,2}([/.-]\d{2,4})?", " ", e["nome"])), norm(e.get("local")), e["m"]), []).append(e)
    out = []
    for es in g.values():
        if len(es) < 6:
            out += es
            continue
        es.sort(key=lambda e: e["inicio"])
        dias = sorted({d for e in es for d in (e.get("dias") or [e["inicio"]])})
        out.append({**es[0], "nome": re.sub(r"[\s·|-]*\d{1,2}[/.-]\d{1,2}([/.-]\d{2,4})?", "", es[0]["nome"]).strip() or es[0]["nome"], "fim": max(e["fim"] for e in es), "dias": dias[:120], "fontes": sorted({f for e in es for f in e["fontes"]})})
    return out


def arrumar(e):
    """Nome e local como a pessoa fala: setor do Sambódromo não é evento separado, e 'Vibra' é o Vibra São Paulo."""
    local = norm(e.get("local"))
    if local == "vibra":
        e["local"], e["cidade"] = "Vibra São Paulo", "São Paulo"
    if "sambodromo" in local and re.search(r"camarote|arquibancada|mesas|carnaval|desfile", e["nome"], re.I) and e["inicio"][5:7] in ("01", "02", "03"):
        e["nome"], e["local"], e["tipo"] = f"Carnaval {e['inicio'][:4]}: desfile das escolas de samba", "Sambódromo do Anhembi", "Cultural"
        e["fim"] = e["inicio"]
    return e


def grande(e):
    if set(e["fontes"]) <= SILENCIOSAS:
        return False
    t = norm(f"{e.get('local') or ''} {e['nome']}")
    return (e.get("publico") or 0) >= PUBLICO_GRANDE or any(g in t for g in GRANDES) or bool({"ticketmaster", "rodeios", "nfeiras"} & set(e["fontes"]))


def main():
    tudo, passado = "--tudo" in sys.argv, sys.argv[sys.argv.index("--passado") + 1] if "--passado" in sys.argv else None
    velha, lugares, cache = carregar(AGENDA, {"eventos": []}), carregar(LUGARES, {}), carregar(PAGINAS, {})
    orc, F.paginas.resta = [10 ** 6 if tudo else MAX_GEO], 10 ** 4 if tudo else MAX_PAGINAS
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    brutos, rel = [], []
    for fid, nome, ler_fonte in FONTES:
        ant = next((x for x in velha.get("fontes", []) if x["id"] == fid), {})
        try:
            its = [dict(e, fonte=fid) for e in ler_fonte(cache, tudo) if e]
            rel.append({"id": fid, "nome": nome, "lidos": len(its), "em": agora} if its else {"id": fid, "nome": nome, "lidos": 0, "em": ant.get("em"), "erro": "nada lido"})
            brutos += its
        except Exception as e:  # noqa: BLE001 - uma fonte fora do ar não derruba as outras
            rel.append({"id": fid, "nome": nome, "lidos": 0, "em": ant.get("em"), "erro": str(e)[:80]})
        print(fid, rel[-1]["lidos"], rel[-1].get("erro", ""), flush=True)
    brutos = [arrumar(e) for e in brutos if not F.NAO_EVENTO.search(e["nome"])]
    for e in brutos:
        if not e.get("cidade") and not e.get("local") and not e.get("endereco"):
            e["cidade"] = cidade_no_texto(e["nome"]) or ""
    # a mesma casa aparece em vários sites: quem informa o endereço empresta para quem só diz o nome
    casa = {}
    for e in brutos + velha["eventos"]:
        if e.get("local") and e.get("endereco") and municipio(e.get("cidade")):
            casa.setdefault(norm(e["local"]), (e["endereco"], e["cidade"]))
    for e in brutos:
        end, cid = casa.get(norm(e.get("local")), (None, None))
        if end and (not e.get("cidade") or (not e.get("endereco") and norm(cid) == norm(e["cidade"]))):
            e["endereco"], e["cidade"] = end, cid
    # fonte que falhou (ou que só lê as páginas novas) não perde o que já tinha trazido
    guardados = [dict(e) for e in velha["eventos"] if e["fim"] >= HOJE]
    calados = {e["id"] for e in guardados if set(e["fontes"]) <= SILENCIOSAS}
    futuro = sorted((e for e in brutos if e["fim"] >= HOJE), key=lambda e: (e["inicio"], -len(e)))
    final = temporadas(juntar(guardados + [e for e in futuro if localizar(e, lugares, orc)]))
    novos = []
    for e in final:
        if not e.get("id"):
            e["id"], e["visto"] = norm(f"{e['nome']} {e['inicio']} {e['m']}").replace(" ", "-")[:110], agora[:10]
            novos.append(e)
        elif e["id"] in calados and not set(e["fontes"]) <= SILENCIOSAS:
            novos.append(e)  # só fonte pequena tinha; agora saiu em bilheteria ou calendário e pode avisar
    final = list({e["id"]: e for e in final}.values())
    nomes = {fid: nome for fid, nome, _ in FONTES}
    campos = ("id", "nome", "inicio", "fim", "dias", "local", "cidade", "m", "publico", "url", "tipo", "fontes", "hora")
    fila = carregar(NOVOS, []) + [{**{k: e[k] for k in campos if e.get(k)}, "fonteNome": nomes.get(next((f for f in e["fontes"] if f not in SILENCIOSAS), e["fonte"]), "Agenda"), "em": agora, **({} if velha["eventos"] else {"carga": 1})} for e in novos if grande(e)]
    salvar(NOVOS, fila[-400:])
    salvar(AGENDA, {"geradoEm": agora, "fontes": rel, "eventos": sorted(final, key=lambda e: (e["inicio"], e["id"]))}, linhas=True)
    limite = (date.fromisoformat(HOJE) - timedelta(days=30)).isoformat()
    salvar(PAGINAS, {u: c for u, c in cache.items() if c["em"] >= limite})
    salvar(LUGARES, lugares)
    print(f"agenda: {len(final)} eventos, {len(novos)} novos, {sum(1 for e in final if e.get('aprox'))} sem endereço exato, {len(lugares)} lugares", flush=True)
    if passado:
        ant = []
        for i, e in enumerate(sorted((e for e in brutos if e["fim"] < HOJE), key=lambda e: e["inicio"], reverse=True)):
            if localizar(e, lugares, orc):
                ant.append(e)
            if i % 500 == 0:
                salvar(LUGARES, lugares)
                print("  passado", i, e["inicio"], len(lugares), "lugares", flush=True)
        salvar(passado, {"geradoEm": agora, "fontes": [], "eventos": juntar(ant)}, linhas=True)
        salvar(LUGARES, lugares)
        print("passado:", len(ant))


if __name__ == "__main__":
    if os.environ.get("SO_IPV4"):  # no computador de casa o IPv6 às vezes trava
        g = socket.getaddrinfo
        socket.getaddrinfo = lambda *a, **k: [x for x in g(*a, **k) if x[0] == socket.AF_INET] or g(*a, **k)
    main()
