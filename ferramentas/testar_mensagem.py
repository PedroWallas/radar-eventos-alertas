"""Confere a mensagem do WhatsApp: marca Faro, frase curta da Hárpia e sem o contador "1x FONTE".
Uso: python ferramentas/testar_mensagem.py"""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitor import SP_TZ, montar_mensagens, periodo_do_voo  # noqa: E402

fonte = {"prioridade": "FONTE", "rotulo": "🆕 Nova data em fonte oficial", "fonte": "Expo Center Norte",
         "titulo": "Expo Center Norte: 44º CIOSP", "link": "https://www.expocenternorte.com.br/eventos/44o-ciosp"}
evento = {"prioridade": "EVENTO", "rotulo": "🎤 Show anunciado", "fonte": "g1", "titulo": "Banda X em SP", "link": "https://g1.test/x"}
manha = datetime(2026, 11, 26, 10, 21, tzinfo=SP_TZ)

m = montar_mensagens([fonte], manha)
assert len(m) == 1, m
print(m[0], end="\n\n")
assert m[0].startswith("🎫 *Expo Center Norte: 44º CIOSP*\n🦅 *Hárpia · Faro* · 26/11 10:21"), m[0]  # o evento primeiro: é o que a notificação mostra
assert "No meu voo da manhã achei esta notícia de criticidade alta:" in m[0]
assert "1x" not in m[0] and "Radar" not in m[0] and "Apê" not in m[0]
assert "🔴 *Nova data em fonte oficial*" in m[0]

alto = dict(evento, prioridade="ALTO", rotulo="🎤 Grande evento anunciado")
m = montar_mensagens([alto, fonte], datetime(2026, 11, 26, 20, 5, tzinfo=SP_TZ))
print(m[0], end="\n\n")
assert "No meu voo da noite achei 2 novidades. A mais importante é de criticidade alta:" in m[0]
assert m[0].startswith("🎫 *Expo Center Norte: 44º CIOSP* (+1)\n"), m[0]
assert m[0].index("Nova data") < m[0].index("Grande evento")  # mais quente primeiro
# notícia comum de show (EVENTO) não toca o celular: fica só no Faro (pedido de Pedro, 10/12/2026)
assert montar_mensagens([evento], manha) == [] and "Banda X" not in montar_mensagens([evento, fonte], manha)[0]

m = montar_mensagens([dict(evento, prioridade="CRITICO")], manha)
assert m[0].startswith("🚨 *Banda X em SP*\n*Faro · ALERTA CRÍTICO*") and "voo da manhã" in m[0]

assert [periodo_do_voo(h) for h in (3, 5, 12, 18)] == ["madrugada", "manhã", "tarde", "noite"]
print("OK: mensagem da Hárpia")

# com card no Faro: data, local, porte e o link do card no lugar do link enorme do Google (Pedro, 16/12/2026)
import monitor as _m  # noqa: E402
_m.CARDS_FARO["the town"] = {"id": "the-town-2027", "nome": "The Town 2027", "inicio": "2027-09-06", "fim": "2027-09-14", "local": "Autódromo de Interlagos", "porte": "Mega"}
tt = dict(alto, titulo="The Town 2027 abre venda de ingressos", link="https://news.google.com/rss/articles/CBMiENORME")
msg = montar_mensagens([tt], manha)[0]
assert "📅 06/09 a 14/09/2027 · Autódromo de Interlagos · porte Mega" in msg and "https://farodemanda.com.br/evento?id=the-town-2027" in msg and "CBMiENORME" not in msg, msg
sem = dict(alto, titulo="Banda Y anuncia show no Allianz Parque", link="https://news.google.com/rss/articles/X", linkReal="https://g1.globo.com/y")
assert "https://g1.globo.com/y" in montar_mensagens([sem], manha)[0]
_m.CARDS_FARO.clear()
print("mensagem com card: ok")


# resumo agrupado por evento (Pedro, 16/12/2026): várias notícias do mesmo evento viram um item com um link só, o do card
_m.CARDS_FARO.clear()
_m.CARDS_FARO["the town"] = {"id": "thetown-2027", "nome": "The Town 2027", "inicio": "2027-09-04", "fim": "2027-09-12", "local": "Autódromo de Interlagos", "porte": "Mega"}
itens = [{"titulo": t, "prioridade": "ALTO", "rotulo": "🎤 Grande evento anunciado", "fonte": "g1", "link": "https://news.google.com/x"}
         for t in ["The Town 2027 abre venda de ingressos", "VIP do The Town esgota em 30 minutos", "Zeca Pagodinho anuncia show extra no Espaço Unimed"]]
txt = _m.montar_mensagens(itens)[0]
assert "• *The Town 2027* · 2 notícias" in txt and txt.count("evento?id=thetown-2027") == 1 and txt.count("news.google.com") == 1, txt
assert "(+1)" in txt.splitlines()[0]  # a chamada conta itens do resumo, não manchetes
_m.CARDS_FARO.clear()
print("resumo agrupado ok")
