"""Resumo às 8h e às 17h: crítico na hora, o resto na fila; a fila sai uma vez por horário e só some se o envio deu certo.
Uso: python ferramentas/testar_resumo.py"""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import monitor as m  # noqa: E402

enviadas, falhar = [], [False]
m.enviar = lambda t: (enviadas.append(t), not falhar[0])[1]
m.carregar_nomes = lambda: None
sp = lambda d, h, mi=0: datetime(2026, 12, d, h, mi, tzinfo=m.SP_TZ)  # noqa: E731

assert m.ultimo_resumo(sp(16, 7)) == sp(15, 17) and m.ultimo_resumo(sp(16, 8)) == sp(16, 8) and m.ultimo_resumo(sp(16, 23)) == sp(16, 17)

it = lambda t, p="ALTO": {"titulo": t, "prioridade": p, "rotulo": "🎤 Grande evento anunciado", "fonte": "g1", "link": "https://x.test/" + t[:3]}  # noqa: E731
vistos, alertas = {"resumoEm": sp(16, 8).isoformat()}, []
novos = [it("Pixies anuncia show no Allianz Parque"), it("Carnaval 2027 na Avenida Paulista terá megashow internacional gratuito", "CRITICO")]
assert m.avisar(novos, vistos, alertas, sp(16, 10))
assert len(enviadas) == 1 and "ALERTA CRÍTICO" in enviadas[0]  # só o crítico saiu na hora
assert novos[0].get("naFila") and not novos[0]["enviado"] and novos[1]["enviado"]
assert m.avisar([], vistos, alertas, sp(16, 16, 50)) and len(enviadas) == 1  # antes das 17h nada
falhar[0] = True
assert not m.avisar([], vistos, alertas, sp(16, 17, 5)) and novos[0].get("naFila")  # envio falhou: fica na fila
falhar[0] = False
assert m.avisar([], vistos, alertas, sp(16, 17, 15)) and "Pixies" in enviadas[-1]
assert novos[0]["enviado"] and "naFila" not in novos[0] and vistos["resumoEm"] == sp(16, 17).isoformat()
n = len(enviadas)
assert m.avisar([], vistos, alertas, sp(16, 17, 25)) and len(enviadas) == n  # não repete o resumo
print("resumo: ok")
