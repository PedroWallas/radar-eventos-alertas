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


def ler(metodo, consulta="", corpo=None):
    try:
        req = urllib.request.Request(f"{BASE}/waInstance{INST}/{metodo}/{TOK}{consulta}", headers={"Content-Type": "application/json"},
                                     data=json.dumps(corpo).encode() if corpo else None)
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.load(r)
    except Exception as e:  # noqa: BLE001 - a mensagem do erro pode trazer o endereço com a chave: só o tipo vai para o log
        print(f"{metodo}: falhou ({type(e).__name__} {getattr(e, 'code', '')})")
        return None


if not (BASE and INST and TOK):
    sys.exit("Green-API não configurado.")
print("conta:", (ler("getStateInstance") or {}).get("stateInstance"))
s = ler("getSettings") or {}
print("intervalo entre mensagens (ms):", s.get("delaySendMessagesMilliseconds"), "| registra entrega:", s.get("outgoingWebhook"), "| registra recebidas:", s.get("incomingWebhook"), "| fila:", len(ler("showMessagesQueue") or []))
so_num = lambda t: "".join(c for c in str(t or "") if c.isdigit())  # noqa: E731
para, grupo, dono = so_num(os.environ.get("WHATSAPP_TO")), os.environ.get("GREENAPI_GRUPO_APE", "").strip(), so_num(str(s.get("wid", "")).split("@")[0])
fim = lambda n: n[-8:]  # noqa: E731 - compara sem DDI, DDD e nono dígito
print("destino é o mesmo número que envia:", bool(para) and fim(para) == fim(dono), "| dígitos do destino:", len(para))
if para:
    r = ler("checkWhatsapp", corpo={"phoneNumber": int(para)}) or {}
    print("destino existe no WhatsApp:", r.get("existsWhatsapp"), "| endereço igual ao cadastrado:", (so_num(str(r.get("chatId")).split("@")[0]) == para) if r.get("chatId") else "não informado")
    cid = str(r.get("chatId") or "")
    print("endereço do WhatsApp: tipo", cid.split("@")[-1] or "?", "| dígitos:", len(so_num(cid.split("@")[0])), "| mesmo final:", fim(so_num(cid.split("@")[0])) == fim(para))
if grupo:
    g = ler("getGroupData", corpo={"groupId": grupo if grupo.endswith("@g.us") else grupo + "@g.us"}) or {}
    ps = g.get("participants") or []
    print("grupo encontrado:", bool(g.get("groupId")), "| participantes:", len(ps), "| conta que envia está no grupo:", any(fim(so_num(str(p.get("id")).split("@")[0])) == fim(dono) for p in ps),
          "| destino está no grupo:", any(fim(so_num(str(p.get("id")).split("@")[0])) == fim(para) for p in ps))
rec = ler("lastIncomingMessages", "?minutes=4320") or []
print("recebidas pela conta em 3 dias:", dict(collections.Counter("grupo do Faro" if grupo and str(m.get("chatId", "")).startswith(grupo.split("@")[0]) else "outras" for m in rec)))
msgs = ler("lastOutgoingMessages", "?minutes=" + os.environ.get("MINUTOS", "4320")) or []
tipo = lambda m: "grupo" if str(m.get("chatId", "")).endswith("@g.us") else "pessoa"  # noqa: E731
print("mensagens:", len(msgs), dict(collections.Counter(f"{tipo(m)}/{m.get('statusMessage')}/{'api' if m.get('sendByApi') else 'celular'}" for m in msgs)))
alvo = os.environ.get("PROCURAR", "").lower()
for m in sorted(msgs, key=lambda m: m.get("timestamp", 0)):
    txt = str(m.get("textMessage") or (m.get("extendedTextMessage") or {}).get("text") or m.get("caption") or "").lower()
    if m.get("sendByApi") and alvo and alvo in txt:
        print(datetime.fromtimestamp(m["timestamp"], SP).strftime("%d/%m %H:%M"), tipo(m), m.get("typeMessage"), m.get("statusMessage"))
