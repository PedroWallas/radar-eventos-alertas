"""Confere a imagem do WhatsApp sem enviar nada: datas, legenda no limite, volta para o texto e o PNG de verdade.
Uso: python ferramentas/testar_imagem.py [pasta para guardar os PNG de exemplo]"""
import io
import os
import sys
from datetime import date, datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import imagem  # noqa: E402
import monitor as m  # noqa: E402

saida = sys.argv[1] if len(sys.argv) > 1 else None
agora = datetime(2026, 12, 25, 17, 0, tzinfo=m.SP_TZ)
n = lambda titulo, pri="ALTO", **k: {"titulo": titulo, "prioridade": pri, "rotulo": "🎤 Grande evento anunciado", "fonte": "g1", "link": "https://news.google.com/" + "x" * 200, **k}  # noqa: E731

# datas
assert imagem.data_longa("2027-04-22") == "22 de abril de 2027"
assert imagem.data_longa("2027-07-01", "2027-07-04") == "1 a 4 de julho de 2027"
assert imagem.data_longa("2026-12-30", "2027-01-02") == "30 de dezembro de 2026 a 2 de janeiro de 2027"
h = date(2026, 12, 25)
assert [imagem.data_curta(*x, h) for x in (("2027-01-10", None), ("2027-07-01", "2027-07-04"), ("2027-04-30", "2027-05-02"), ("2028-01-05", None))] == ["10/01", "1 a 4/07", "30/04 a 02/05", "05/01/28"]
d = m.dados_do_item([n("Jogo X · 30/12, 02/01/2027 · Neo Química Arena, São Paulo")])
assert (d["nome"], d["inicio"], d["fim"], d["local"]) == ("Jogo X", "2026-12-30", "2027-01-02", "Neo Química Arena"), d

# manchete da internet não vira código na página; card com data ruim derruba só a imagem
assert "<img" not in m.montar_mensagens([n("<img src=x onerror=alert(1)> anuncia show")], agora)[0].quadro
m.EVENTOS_FARO[:] = ["banda z", "revisiting creedence", "anime friends"]
m.CARDS_FARO["banda z"] = {"id": "z", "nome": "Banda Z", "inicio": "a definir"}
ruim = m.montar_mensagens([n("Banda Z anuncia show")], agora)
assert len(ruim) == 1 and ruim[0].quadro is None and "Banda Z" in ruim[0]
m.CARDS_FARO.clear()

# legenda: cabe inteira, ou corta por item inteiro e conta o que ficou de fora
curto, longo = m.montar_mensagens([n("Banda A anuncia show")], agora)[0], m.montar_mensagens([n(f"Banda {x * 9} anuncia show no Allianz Parque") for x in "ABCDEFG"], agora)[0]
assert m.legenda(curto) == curto and m.tamanho(longo) > 1024
leg = m.legenda(longo)
fora = longo.count("\n• ") - leg.count("\n• ")
assert m.tamanho(leg) <= 1024 and fora and leg.endswith(f"e mais {fora} no Faro: https://farodemanda.com.br") and leg.startswith(longo.split("\n")[0]), leg
assert m.legenda("x" * 2000) is None

# "Paulista" de cidade não é a avenida
crit = lambda t: (m.classificar({"titulo": t}) or [""])[0] == "CRITICO"  # noqa: E731
assert crit("Réveillon da Paulista terá shows gratuitos de Joelma e Alcione") and crit("Avenida Paulista terá megashow gratuito")
assert not crit("2º Réveillon de Lençóis Paulista terá show gratuito do Katinguelê") and not crit("Bragança Paulista terá megashow gratuito")

# envio: quem recebe foto, e a volta para o texto quando a foto falha (rede simulada)
chamadas, falha = [], []


class Resp(io.BytesIO):
    status = 200


def rede(req, timeout=0):
    chamadas.append((req.full_url.split("/")[-2], req.data, req.host))
    if "sendFileByUpload" in req.full_url and falha:
        raise OSError("sem rede")
    return Resp(b'{"idMessage":"1"}')


m.urllib.request.urlopen, real, gerar = rede, m.urllib.request.urlopen, imagem.gerar
os.environ.update(GREENAPI_URL="https://7103.api.greenapi.com", GREENAPI_INSTANCE="1", GREENAPI_TOKEN="t")
imagem.gerar = lambda q: b"\x89PNGfoto"
for modo, chat, espera in (("", "5511@c.us", ["sendMessage"]), ("eu", "5511@c.us", ["sendFileByUpload"]), ("eu", "1@g.us", ["sendMessage"]), ("todos", "1@g.us", ["sendFileByUpload"])):
    os.environ["IMAGEM_WHATSAPP"] = modo
    chamadas.clear()
    assert m._greenapi_enviar(chat, curto) and [c[0] for c in chamadas] == espera, (modo, chat, chamadas)
assert chamadas[0][2] == "7103.media.greenapi.com"
assert "Banda A".encode() in chamadas[0][1] and b"\x89PNGfoto" in chamadas[0][1] and b'name="caption"' in chamadas[0][1]
falha.append(1)
chamadas.clear()
assert m._greenapi_enviar("1@g.us", curto) and [c[0] for c in chamadas] == ["sendFileByUpload", "sendMessage"]
assert m._greenapi_enviar("1@g.us", "aviso escrito à mão")  # texto comum continua igual
m.urllib.request.urlopen, imagem.gerar = real, gerar

# PNG de verdade
m.CARDS_FARO.update({"revisiting creedence": {"id": "c", "nome": "Revisiting Creedence", "inicio": "2027-04-22", "fim": "2027-04-22", "local": "Espaço Unimed", "porte": "Médio"},
                     "anime friends": {"id": "a", "nome": "Anime Friends 2027", "inicio": "2027-07-01", "fim": "2027-07-04", "local": "Distrito Anhembi", "porte": "Grande"}})
exemplos = {
    "critico": [n("Réveillon da Paulista terá 14 horas de shows e 16 minutos de queima de fogos silenciosos", "CRITICO", fonte="Prefeitura de São Paulo")],
    "unica": [n("Revisiting Creedence confirma show no Espaço Unimed em abril de 2027")],
    "unica-sem-card": [n("ATRAÇÃO CONFIRMADA 🎶 Cinco anos depois, Caetano Veloso voltará a se apresentar no palco do Nômade Festival. O cantor se apresenta em 25 de abril, o segundo dia do evento. No mesmo dia de Caetano, se apresentam BaianaSystem", fonte="Instagram")],
    "resumo": [n("Camarote Fiel Torcedor Corinthians x Grêmio Novorizontino · 10/01/2027 · Neo Química Arena, São Paulo", "FONTE"), n("LiSA fará primeiro show no Brasil durante o Anime Friends 2027"), n("Anime Friends 2027 anuncia show de LiSA"),
               n("Paulista fã de Shakira gastou mais de R$ 3 mil para viajar a SC e ver cantora antes do anúncio de cancelamento do megashow"), n("Hotéis de São Paulo projetam alta na ocupação durante as férias de janeiro", "COMERCIAL+"), n("Centro de convenções terá salão de 9 mil m²", "COMERCIAL")],
    "resumo-sem-data": [n("Hotéis de São Paulo projetam alta na ocupação durante as férias de janeiro", "COMERCIAL+", fonte="Mercado & Eventos"), n("Centro de convenções terá salão de 9 mil m²", "COMERCIAL")],
}
if not imagem.chrome():
    sys.exit("Sem Google Chrome neste computador: PNG não conferido.")
for nome, itens in exemplos.items():
    msg = m.montar_mensagens(itens, agora)[0]
    png = msg.png()
    assert png and len(png) > 20000, nome
    if saida:
        os.makedirs(saida, exist_ok=True)
        with open(os.path.join(saida, nome + ".png"), "wb") as f:
            f.write(png)
    print(nome, len(png) // 1024, "KB")
print("OK: imagem do WhatsApp")
