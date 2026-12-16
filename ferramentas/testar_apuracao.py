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
print("apuração: ok")
