"""Confere se o WhatsApp está entregando: estado da conta no Green-API e situação das mensagens dos últimos dias.

O log deste repositório é público: aqui só sai estado, hora e contagem. Nunca número, id de conversa, chave ou texto.
"""
import collections
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

BASE, INST, TOK = (os.environ.get(k, "").strip().rstrip("/") for k in ("GREENAPI_URL", "GREENAPI_INSTANCE", "GREENAPI_TOKEN"))
SP = timezone(timedelta(hours=-3))


def ler(metodo, consulta=""):
    try:
        with urllib.request.urlopen(f"{BASE}/waInstance{INST}/{metodo}/{TOK}{consulta}", timeout=40) as r:
            return json.load(r)
    except Exception as e:  # noqa: BLE001 - a mensagem do erro pode trazer o endereço com a chave: só o tipo vai para o log
        print(f"{metodo}: falhou ({type(e).__name__} {getattr(e, 'code', '')})")
        return None


if not (BASE and INST and TOK):
    sys.exit("Green-API não configurado.")
print("conta:", (ler("getStateInstance") or {}).get("stateInstance"))
s = ler("getSettings") or {}
print("intervalo entre mensagens (ms):", s.get("delaySendMessagesMilliseconds"), "| fila:", len(ler("showMessagesQueue") or []))
msgs = ler("lastOutgoingMessages", "?minutes=" + os.environ.get("MINUTOS", "4320")) or []
tipo = lambda m: "grupo" if str(m.get("chatId", "")).endswith("@g.us") else "pessoa"  # noqa: E731
print("mensagens:", len(msgs), dict(collections.Counter(f"{tipo(m)}/{m.get('statusMessage')}/{'api' if m.get('sendByApi') else 'celular'}" for m in msgs)))
alvo = os.environ.get("PROCURAR", "").lower()
for m in sorted(msgs, key=lambda m: m.get("timestamp", 0)):
    txt = str(m.get("textMessage") or (m.get("extendedTextMessage") or {}).get("text") or "").lower()
    if m.get("sendByApi") and alvo and alvo in txt:
        print(datetime.fromtimestamp(m["timestamp"], SP).strftime("%d/%m %H:%M"), tipo(m), m.get("statusMessage"))
