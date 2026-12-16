"""Apuração antes do WhatsApp: crítico só com anúncio real e nada repetido do mesmo evento na mesma fase.
Uso: python ferramentas/testar_apuracao.py"""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import monitor as m  # noqa: E402

c = lambda t: (m.classificar({"titulo": t}) or ("",))[0]  # noqa: E731
# crítico de verdade x manchetes que só carregavam a palavra (todas saíram como crítico entre 11 e 15/12/2026)
assert c("Carnaval 2027 na Avenida Paulista terá megashow internacional gratuito em trio elétrico") == "CRITICO"
for t in ["Agência de Comunicação - Datafolha: 9 em cada 10 frequentadores aprovam Paulista Aberta e megashow na avenida",
          "Prefeitura de SP prevê gastar R$ 20 milhões no Show da Virada na Paulista",
          "Thiaguinho prepara megashow de 25 anos de carreira com Péricles, Belo, Gloria Groove e mais",
          "Cidades da região de Campinas preparam programações natalinas gratuitas com shows e desfiles"]:
    assert c(t) != "CRITICO", t

assert m.evento_e_fase("The Town 2027: Pista Premium esgota em 15 minutos") == ("the town", "esgotou")
assert m.evento_e_fase("The Town 2027 abre venda de ingressos nesta terça") == ("the town", "venda")
assert m.evento_e_fase("Zeca Pagodinho anuncia show extra no Espaço Unimed")[1] == "extra"

# o dia 15/12/2026 de verdade: 14 avisos do The Town viram um por fase
dia = ["The Town 2027: que horas começam as vendas e valores de ingressos", "The Town 2027 inicia venda de ingressos com preços a partir de R$ 470",
       "The Town 2027 abre venda de ingressos nesta terça", "The Town 2027: venda de ingressos começa hoje; veja preços e onde comprar",
       "Venda de ingressos para The Town tem fila de espera de mais de uma hora", "Primeiros ingressos para área VIP do The Town esgotam em pouco mais de 30 minutos",
       "The Town 2027: Pista Premium esgota em 15 minutos; veja ingressos disponíveis", "Em tempo recorde: Todos os ingressos do The Town Card foram esgotados em apenas 87 minutos",
       "The Town Card esgota em 87 minutos; festival ainda terá venda geral de ingressos", "Zeca Pagodinho anuncia show extra no Espaço Unimed"]
vistos, alertas, t0, passou = {}, [], datetime(2026, 12, 15, 5, tzinfo=timezone.utc), []
for i, titulo in enumerate(dia):
    x = {"titulo": titulo, "prioridade": "ALTO", "detectadoEm": (t0 + timedelta(hours=i)).isoformat()}
    m.apurar([x], vistos, alertas, t0 + timedelta(hours=i))
    if not x.get("repetida"):
        x["enviado"] = True
        passou.append(titulo)
    alertas.append(x)
assert passou == [dia[0], dia[5], dia[9]], passou  # venda, esgotou, Zeca
# a mesma fase volta a avisar depois do prazo, e o mesmo fato sem evento conhecido não repete
x = {"titulo": "The Town 2027 abre venda geral", "prioridade": "ALTO"}
m.apurar([x], vistos, alertas, t0 + timedelta(days=31))
assert not x.get("repetida")
y = [{"titulo": "Zeca Pagodinho anuncia show extra no Espaço Unimed em março", "prioridade": "ALTO"}]
m.apurar(y, vistos, alertas, t0 + timedelta(days=1))
assert y[0].get("repetida")
# o que é repetido não sai na mensagem
assert m.montar_mensagens([dict(y[0], fonte="g1", link="https://x", rotulo="🎤 Grande evento anunciado")]) == []
# atração nova de festival já avisado avisa; a mesma atração de novo, não (Pedro, 16/12/2026: "por que não armazenamos?")
assert m.atracoes("BUDAH é confirmada no Nômade Festival 2027 ao lado de BaianaSystem e Gilberto Gil")[0] == "budah"
assert m.atracoes("Faltam 100 dias para o Lollapalooza Brasil 2027: 9 atrações do festival somam 30 indicações ao próximo Grammy") == []
v, t1, saiu = {}, datetime(2026, 12, 7, tzinfo=timezone.utc), []
for i, titulo in enumerate(["Lollapalooza confirma sideshows de ADÉLA e SANTOS BRAVOS em São Paulo",
                            "Lollapalooza 2027 confirma Four Tet e TOMORA em sideshow",
                            "Lollapalooza 2027: Four Tet faz sideshow em São Paulo; veja como comprar",  # venda: fase nova, avisa
                            "Four Tet e TOMORA são confirmados em sideshow do Lollapalooza",  # mesma atração: não
                            "BUDAH é confirmada no Nômade Festival 2027 e fará sua estreia",
                            "BUDAH é confirmada no Nômade Festival 2027 ao lado de BaianaSystem e Gilberto Gil"]):  # o print duplicado
    x = {"titulo": titulo, "prioridade": "ALTO"}
    m.apurar([x], v, [], t1 + timedelta(days=i))
    saiu += [] if x.get("repetida") else [i]
assert saiu == [0, 1, 2, 4], saiu
assert "a:tomora" in v["avisados"]["lollapalooza"]  # fica guardado em vistos.json
# nomes dos cards do Faro viram chave curta; manchete usada como nome e palavra solta de tipo de evento ficam de fora
assert m.chave_evento("Slayer · Reign in Blood 40 anos") == "slayer"
assert m.chave_evento("SIMASP 2027 · Simpósio de Oftalmologia") == "simasp"
assert m.chave_evento("Roberto Carlos fará show no Ginásio do Corinthians; confira") is None
assert m.chave_evento("Carnaval") is None and m.chave_evento("Xuxa") is None
m.EVENTOS_FARO[:] = ["pixies"]
assert m.evento_e_fase("Pixies anuncia show extra em São Paulo") == ("pixies", "extra")
# card de uma palavra só não pega outro nome colado a ela (manchetes reais de dez/2026)
m.EVENTOS_FARO[:] = ["jungle", "simone", "livinho"]
assert m.evento_e_fase("Rio: Jungle Fight 158 tem ingresso grátis no Riocentro")[0] is None
assert m.evento_e_fase("Simone Mendes anuncia show no Allianz")[0] is None
assert m.evento_e_fase("Simone anuncia show em SP")[0] == "simone"
assert m.evento_e_fase("Mc Livinho traz turnê de despedida a BH")[0] == "livinho"
assert m.evento_e_fase("Sideshows Lollapalooza 2027: Lola Young, Geese e mais em SP")[0] == "lollapalooza"  # lista fixa não passa pela regra
m.EVENTOS_FARO[:] = []
# a memória aprende uma vez com o que já foi mandado: o BUDAH de 11/12 barra o de 16/12 mesmo com a memória vazia
v = {}
antigo = [{"titulo": "BUDAH é confirmada no Nômade Festival 2027 e fará sua estreia", "prioridade": "ALTO", "enviado": True, "detectadoEm": "2026-12-11T17:51:00+00:00"}]
x = {"titulo": "BUDAH é confirmada no Nômade Festival 2027 ao lado de BaianaSystem e Gilberto Gil", "prioridade": "ALTO"}
m.apurar([x], v, antigo, datetime(2026, 12, 16, 14, 40, tzinfo=timezone.utc))
assert x.get("repetida") and v["avisadosSemeado"], v
print("apuração: ok")
