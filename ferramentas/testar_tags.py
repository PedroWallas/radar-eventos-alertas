"""Teste das tags (tags.py e aplicar_tags do monitor): quem passa para o WhatsApp. Sem rede: python ferramentas/testar_tags.py"""
import json
import os
import sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, RAIZ)
import monitor as M  # noqa: E402
import tags as T  # noqa: E402

BASE = json.load(open(os.path.join(RAIZ, "estado", "tags.json"), encoding="utf-8"))
BASE = [t for t in BASE if t["dim"] != "propria"]


def com(**niveis):
    return T.Tags([dict(t, nivel=niveis.get(t["id"].replace("-", "_"), 1)) for t in BASE])


p = com()
assert "rock" in p.de("Placebo anuncia show em São Paulo") and "show-outros" not in p.de("Placebo anuncia show em São Paulo")
assert p.de("Assunto qualquer") == ["outros"] and "chuva" in p.de("Temporal alaga Marginal Tietê")
show = p.de("Placebo anuncia show no MorumBIS")
assert p.passa(show, True) and not p.passa(show, False)  # no padrão, o mesmo de sempre: só o importante
assert not com(rock=0).passa(show, True) and not com(l_morumbis=0).passa(show, True) and not com(f_anuncio=0).passa(show, True)
assert com(tecnologia=2).passa(p.de("Meetup de Python no Cubo"), False) == "tecnologia"

propria = {"id": "p-housi", "nome": "Housi", "grupo": "Minhas tags", "dim": "propria", "palavras": ["housi", "charlie+studios"], "nao": [], "nivel": 2, "soSp": True}
q = T.Tags([propria] + [dict(t, nivel=0) for t in BASE])
assert q.passa(q.de("Housi abre prédio em São Paulo"), False) == "p-housi" and "p-housi" not in q.de("Housi abre prédio em Recife")
assert list(q.buscas()) == ['"housi" São Paulo', '"charlie" "studios" São Paulo'] and not T.Tags([dict(propria, nivel=0)]).buscas()


def n(t, pri="REGISTRO"):
    return {"titulo": t, "prioridade": pri, "rotulo": "x", "fonte": "F", "link": "https://x"}


r = M.aplicar_tags([n("Placebo anuncia show no MorumBIS", "ALTO"), n("Meetup de Python no Cubo"), n("Pixies faz show no Pacaembu", "ALTO")], com(tecnologia=2, l_pacaembu=0))
assert [(x["prioridade"], bool(x.get("silenciada"))) for x in r] == [("ALTO", False), ("TAG", False), ("ALTO", True)]
m = "\n".join(M.montar_mensagens(r))
assert "Placebo" in m and "Meetup" in m and "Pixies" not in m and "Tecnologia e IA" in m
assert M.aplicar_tags([n("X", "ALTO")], None)[0].get("silenciada") is None  # sem lista, avisa como sempre avisou
assert M.montar_mensagens(M.aplicar_tags([n("Placebo anuncia show no MorumBIS", "ALTO")], com(rock=0))) == []
assert sum(x["prioridade"] == "TAG" for x in M.aplicar_tags([n(f"Meetup {i} de Python") for i in range(40)], com(tecnologia=2))) == M.MAX_POR_TAG

M.carregar = lambda c, d: {"itens": [{"t": "Meetup de Python no Cubo", "u": "https://a", "f": "A", "p": "2026-12-04T10:00:00", "d": "2026-12-04T11:00:00"}, {"t": "Hackathon no Cubo", "u": "https://b", "f": "B", "p": "2026-12-03T10:00:00", "d": "2026-12-03T11:00:00"}]}
v = {"chaves": []}
assert M.da_cidade(v, [], set(), com(tecnologia=2)) == [] and v["cidadeAte"] == "2026-12-04T11:00:00"  # na primeira vez não manda o que já estava guardado
v["cidadeAte"] = "2026-12-04T00:00:00"
assert [x["titulo"] for x in M.da_cidade(v, [], set(), com(tecnologia=2))] == ["Meetup de Python no Cubo"] and M.da_cidade(v, [], set(), com(tecnologia=2)) == []
print("tags: ok")
