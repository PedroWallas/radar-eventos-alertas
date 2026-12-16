"""Busca no Google Notícias: 429 espera e tenta de novo, e a rodada fica mais devagar; outro erro sobe na hora.
Uso: python ferramentas/testar_busca.py"""
import io
import os
import sys
import urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import monitor as m  # noqa: E402

RSS = b"<rss><channel><item><title>Show anunciado - g1</title><link>https://x.test</link></item></channel></rss>"
chamadas = []


def falso(codigos):
    def abrir(req, timeout=0):
        chamadas.append(1)
        c = codigos.pop(0)
        if c != 200:
            raise urllib.error.HTTPError(req.full_url, c, "x", {}, None)
        return io.BytesIO(RSS)
    return abrir


m.time.sleep = lambda s: None
m.urllib.request.urlopen = falso([429, 200])
assert m.buscar("show", espera=0) and len(chamadas) == 2 and m.PAUSA["s"] == 2.4
m.urllib.request.urlopen = falso([403])
try:
    m.buscar("show", espera=0)
    raise AssertionError("403 devia subir")
except urllib.error.HTTPError as e:
    assert e.code == 403 and len(chamadas) == 3
m.PAUSA["inicio"] -= 999  # passou do teto: não espera mais
m.urllib.request.urlopen = falso([429])
try:
    m.buscar("show", espera=0)
    raise AssertionError("429 fora do teto devia subir")
except urllib.error.HTTPError:
    pass
print("busca: ok")
