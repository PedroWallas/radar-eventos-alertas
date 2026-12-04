"""Tags das notícias: quais cada manchete tem e se ela vai para o WhatsApp.

Quem liga, desliga e cria tags é o time, no Faro (aba Consultar a Hárpia). Este arquivo só lê a lista em /publico/tags e aplica a mesma regra
do painel (dashboard/tags.js): palavra inteira, "comeca*" e "uma+outra". Sem resposta do Faro vale a última lista boa, em estado/tags.json.
"""
import json
import os
import re
import unicodedata
import urllib.request

URL = os.environ.get("FARO_TAGS_URL", "https://faro.radar-eventos.workers.dev/publico/tags")
COPIA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "estado", "tags.json")
OUTROS = "outros"


def n(s):
    s = unicodedata.normalize("NFD", str(s or ""))
    s = re.sub("[̀-ͯ]", "", s).lower().replace("&", " e ")
    return re.sub(r"[^a-z0-9*+]+", " ", s).strip()


def texto(s):
    t = re.sub(r" +", " ", re.sub(r"[*+]", " ", n(s))).strip()
    return " " + re.sub(r"^visite sao paulo calendario de eventos ", "", t) + " "


def _re(p):
    return " " + p.replace("*", "[a-z0-9]*") + " "


def _regra(lista):
    simples = [p for p in lista if "+" not in p]
    juntas = [[re.compile(_re(x.strip())) for x in p.split("+")] for p in lista if "+" in p]
    r = re.compile("|".join(map(_re, simples))) if simples else None
    return lambda t: bool(r and r.search(t)) or any(all(x.search(t) for x in j) for j in juntas)


class Tags:
    def __init__(self, lista):
        self.lista = lista
        self.por_id = {t["id"]: t for t in lista}
        self.regras = [(t, _regra(t["palavras"]), _regra(t["nao"]) if t.get("nao") else None) for t in lista if t["palavras"]]
        self.de_sp = _regra(["sao paulo", "sp", "paulist*", "santos", "guarulhos"] + [p for t in lista if t["dim"] == "lugar" for p in t["palavras"] if "+" not in p])
        self.proprias = [t for t in lista if t["dim"] == "propria"]

    def de(self, titulo):
        t, achou, grupos = texto(titulo), [], set()
        for tag, sim, nao in self.regras:
            if not tag.get("resto") and sim(t) and not (nao and nao(t)) and not (tag.get("soSp") and not self.de_sp(t)):
                achou.append(tag)
                grupos.add(tag["grupo"])
        achou += [tag for tag, sim, nao in self.regras if tag.get("resto") and tag["grupo"] not in grupos and sim(t) and not (nao and nao(t))]
        ids = [x["id"] for x in achou]
        return ids if any(x["dim"] in ("assunto", "propria") for x in achou) else ids + [OUTROS]

    def nivel(self, i):
        return (self.por_id.get(i) or {}).get("nivel", 1)

    def passa(self, ids, importante):
        """Vai para o WhatsApp? Nível 0 desligada, 1 só o importante, 2 tudo. Devolve a tag que decidiu, ou None."""
        da = lambda d: [i for i in ids if (self.por_id.get(i) or {"dim": "assunto"})["dim"] == d]  # noqa: E731
        minhas = da("propria")
        for i in minhas:
            if self.nivel(i) == 2:
                return i
        if minhas and all(self.nivel(i) == 0 for i in minhas):
            return None
        for d in ("fase", "lugar"):
            l = da(d)
            if l and all(self.nivel(i) == 0 for i in l):
                return None
        l = minhas + da("assunto")
        return next((i for i in l if self.nivel(i) == 2), None) or (next((i for i in l if self.nivel(i) == 1), None) if importante else None)

    def buscas(self):
        """Uma tag criada pelo time também precisa ser procurada, não só reconhecida no que já chega."""
        out = {}
        for t in self.proprias:
            if self.nivel(t["id"]):
                for p in [p for p in t["palavras"] if len(p) > 2][:4]:
                    out[" ".join(f'"{x.strip()}"' if "*" not in x else x.replace("*", "").strip() for x in p.split("+")) + (" São Paulo" if t.get("soSp") else "")] = t["id"]
        return out


def carregar():
    """Lista do Faro; se ele não responder, a última que funcionou. Sem nenhuma das duas, devolve None e o monitor avisa como sempre avisou."""
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "RadarEventos/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            lista = json.loads(r.read().decode("utf-8"))["tags"]
        if len(lista) > 50:
            with open(COPIA, "w", encoding="utf-8", newline="\n") as f:
                f.write("[\n" + ",\n".join(json.dumps(t, ensure_ascii=False, separators=(",", ":")) for t in lista) + "\n]\n")
            return Tags(lista)
    except Exception as e:  # noqa: BLE001
        print(f"Tags: o Faro não respondeu ({e}); usando a última lista.")
    try:
        with open(COPIA, encoding="utf-8") as f:
            return Tags(json.load(f))
    except (OSError, ValueError):
        return None
