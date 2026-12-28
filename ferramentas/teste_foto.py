"""Manda os dois últimos avisos sem card de novo, com imagem e link curto, SÓ para o número de Pedro (WHATSAPP_TO), marcado como TESTE. O grupo nunca recebe.
Uso: botão "Run workflow" em "Testar foto no WhatsApp"."""
import os
import re
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import monitor as m  # noqa: E402

m.carregar_nomes()
ultimo = [a for a in m.carregar(m.ALERTAS, []) if a.get("enviado") and a["prioridade"] in m.AVISA_CELULAR and not m.card_de(a["titulo"])[1]][-2:]  # com card, o link é o do evento, não o curto
msg = m.montar_mensagens([{k: v for k, v in a.items() if k not in ("repetida", "silenciada")} for a in ultimo], datetime.now(m.SP_TZ))[0]
png, para = msg.png(), re.sub(r"\D", "", os.environ.get("WHATSAPP_TO", ""))
print("links curtos na mensagem:", msg.count(m.FARO + "/n/"))
print("imagem:", len(png) // 1024 if png else "não saiu", "KB")
if not (png and para and m._greenapi_foto(para + "@c.us", "🧪 *TESTE* (notícias que já tinham chegado)\n\n" + msg, png)):
    sys.exit("A foto não foi aceita.")
print("Foto aceita pela Green-API.")
