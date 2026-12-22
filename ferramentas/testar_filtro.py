"""Teste do filtro de eventos: o que vai ao celular e o que é a mesma notícia. Sem rede: python ferramentas/testar_filtro.py"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import monitor as m  # noqa: E402

# Anúncios reais que o filtro antigo deixou passar em branco (novembro e dezembro de 2026)
for t in ["Starship anuncia show em São Paulo em maio de 2027", "Andrea Bocelli fará shows em Fortaleza, Recife, Curitiba e São Paulo em 2027", "Shakira confirma 4 shows no Brasil entre 2026 e 2027",
          "Queens of the Stone Age anuncia show solo no Brasil em 2027", "BABYMONSTER anuncia show em São Paulo para março de 2027", "Faith No More tem ingressos à venda para show em São Paulo",
          "Barretos 2027 anuncia line-up da Festa do Peão", "The Town 2027 anuncia Bon Jovi em show único no Brasil", "Grande Prêmio São Paulo de Fórmula 1 abre venda de ingressos"]:
    c = m.classificar({"titulo": t})
    assert c and c[0] in ("EVENTO", "ALTO"), (t, c)
for t in ["Athletico x São Paulo: venda de ingressos para a torcida visitante", "Festival da Primavera de Morro de São Paulo anuncia shows", "Prefeitura de Campinas reforma praça", "CCXP 2026: confira o guia completo de todos os painéis"]:
    c = m.classificar({"titulo": t})
    assert not c or c[0] == "REGISTRO", (t, c)

mesma = lambda a, b: m.mesma_noticia(m.assunto(a), m.assunto(b))  # noqa: E731
assert not mesma("Placebo anuncia show em São Paulo em 2027", "Pixies anuncia show em São Paulo em 2027")
assert not mesma("The Town 2027 anuncia Bon Jovi", "The Town 2027 anuncia Slipknot")
assert not mesma("Xuxa anuncia show em São Paulo", "Xuxa esgota show em São Paulo")  # o mesmo show em outra fase é notícia nova
assert mesma("The Town 2027 anuncia Bon Jovi em show único no Brasil", "Bon Jovi é confirmado no The Town 2027; veja quando comprar ingressos")
assert mesma("Andrea Bocelli anuncia quatro shows no Brasil em 2027", "Andrea Bocelli fará shows em Fortaleza, Recife, Curitiba e São Paulo em 2027")

# Eventos da agenda: a primeira carga só vira registro com data (card no Faro); evento novo avisa, se ainda não saiu por notícia
with tempfile.TemporaryDirectory() as d:
    m.AGENDA_NOVOS = os.path.join(d, "n.json")
    base = {"fim": "2027-03-18", "inicio": "2027-03-18", "local": "Suhai Music Hall", "cidade": "São Paulo", "m": "3550308", "url": "https://x.test", "fontes": ["ticketmaster"], "publico": 12000}
    json.dump([{**base, "id": "a", "nome": "BABYMONSTER", "em": "2026-12-03T01:00", "carga": 1, "hora": "20:00"}, {**base, "id": "b", "nome": "A Perfect Circle", "em": "2026-12-03T04:00"},
               {**base, "id": "c", "nome": "Andrea Bocelli", "em": "2026-12-03T04:00"}, {**base, "id": "d", "nome": "Rodeio", "m": "3505500", "cidade": "Barretos", "em": "2026-12-03T04:00"}], open(m.AGENDA_NOVOS, "w"))
    vistos, novos, al, rec = {}, [], [], [m.assunto("Andrea Bocelli anuncia quatro shows no Brasil em 2027")]
    m.da_agenda(vistos, novos, rec, al)
    assert [x["id"] for x in novos] == ["agenda:b", "agenda:d"] and [x["id"] for x in al] == ["agenda:a", "agenda:c"], (novos, al)
    assert al[0]["evento"]["inicio"] == "2027-03-18" and "evento" not in novos[1]
    assert al[0]["evento"]["hora"] == "20:00" and "hora" not in al[1]["evento"]  # hora da bilheteria vai para o card do Faro
    assert "18/03/2027 · Suhai Music Hall, São Paulo" in novos[0]["titulo"]
    m.da_agenda(vistos, novos, rec, al)
    assert len(novos) == 2  # não repete
    # Só o grande toca o celular, e no máximo MAX_AGENDA_AVISO por rodada (fonte nova chegou com 155 eventos de uma vez)
    pequeno = {**base, "publico": 4000, "local": "Teatro Ruth Escobar"}
    json.dump([{**pequeno, "id": "p1", "nome": "Peça pequena", "em": "2026-12-04T01:00"}, {**pequeno, "id": "p2", "nome": "Show no estádio", "local": "Allianz Parque", "em": "2026-12-04T01:00"}]
              + [{**base, "id": f"g{i}", "nome": n, "em": "2026-12-04T01:00"} for i, n in enumerate(["Feicon", "Bett Brasil", "Hospitalar", "Fenatran", "Agrishow", "Beauty Fair", "Intermodal", "Expo Revestir"])], open(m.AGENDA_NOVOS, "w"))
    novos, al = [], []
    m.da_agenda(vistos, novos, rec, al)
    assert [x["id"] for x in novos] == ["agenda:p2", "agenda:g0", "agenda:g1", "agenda:g2", "agenda:g3"], [x["id"] for x in novos]
    assert sorted(x["id"] for x in al) == ["agenda:g4", "agenda:g5", "agenda:g6", "agenda:g7", "agenda:p1"], [x["id"] for x in al]  # ficam no Faro, sem aviso
print("filtro: ok")
