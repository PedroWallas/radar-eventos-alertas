"""Imagem que vai junto da mensagem do WhatsApp (pedido de Pedro, 26/12/2026; visual escolhido por ele: Calendário, com a novidade única na Folha).

O modelo é uma página (modelo.html) que o Google Chrome do servidor do GitHub vira PNG: não instala nada.
gerar() devolve None em qualquer falha, e a mensagem sai só com o texto. O aviso nunca espera pela imagem.
"""
import html
import os
import re
import shutil
import subprocess
import tempfile
from datetime import date

AQUI = os.path.dirname(os.path.abspath(__file__))
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
LADO = 1080
LOGO = ('<svg viewBox="0 0 384 384" fill="#0075ff"><g transform="translate(24 -2)"><path d="M83 15Q88 18 93 29Q96 35 90 41C44 71 39 132 85 175Q91 180 89 187L85 198Q80 207 72 203C10 159 8 71 69 18Q76 12 83 15Z'
        'M253 15Q261 12 269 18C331 71 327 159 266 203Q257 207 252 198L248 187Q246 180 252 175C298 132 293 71 247 41Q241 35 244 29Q249 18 253 15Z"/><circle cx="168" cy="114" r="47"/>'
        '<path d="M123 181H213Q222 181 225 189L247 242Q250 251 240 251H96Q86 251 89 242L111 189Q114 181 123 181ZM92 272H244Q252 272 256 280L290 368Q294 381 280 381H56Q42 381 46 368L80 280Q83 272 92 272Z"/></g></svg>')
ANEIS = ('<svg class="aneis" viewBox="0 0 1080 1080" fill="none" stroke="#202020" stroke-width="2">'
         + "".join(f'<circle cx="1000" cy="90" r="{r}" opacity="{1 - i * .18:.2f}"/>' for i, r in enumerate((90, 200, 310, 420, 530))) + '<circle cx="1000" cy="90" r="10" fill="#202020"/></svg>')


def e(t):
    return html.escape(str(t or ""))  # manchete vem da internet: nunca entra crua na página


def data_longa(ini, fim=None):
    a, b = date.fromisoformat(ini[:10]), date.fromisoformat((fim or ini)[:10])
    longa = f"{b.day} de {MESES[b.month - 1]} de {b.year}"
    if a == b:
        return longa
    if a.year != b.year:
        return f"{a.day} de {MESES[a.month - 1]} de {a.year} a {longa}"
    return f"{a.day} a {longa}" if a.month == b.month else f"{a.day} de {MESES[a.month - 1]} a {longa}"


def data_curta(ini, fim, hoje):
    a, b = date.fromisoformat(ini[:10]), date.fromisoformat((fim or ini)[:10])
    ano = f"/{b.year % 100}" if (b.year - hoje.year) * 12 + b.month - hoje.month > 11 else ""  # a mais de um ano, o ano faz falta
    curta = f"{b:%d/%m}{ano}"
    if a == b:
        return curta
    return f"{a.day} a {b.day}/{b:%m}{ano}" if (a.year, a.month) == (b.year, b.month) else f"{a:%d/%m} a {curta}"


def quadro_critico(x, quando):
    data = data_longa(x["inicio"], x.get("fim")) if x.get("inicio") else "Data a conferir"
    sob = x.get("local") or f"A notícia é de: {x['fonte']}"
    return (f'<section class="q critico"><div class="topo"><b>Alerta crítico</b><span>{e(quando)}</span></div><h1>{e(x["manchete"])}</h1>'
            f'<div class="caixa"><b>{data}</b>{e(sob)}</div>{pe("farodemanda.com.br")}</section>')


def quadro_unica(x, quando):
    linhas = [x.get("local"), x.get("porte") and "porte " + x["porte"], x["n"] > 1 and f"{x['n']} notícias"]
    if not x.get("inicio") and not x.get("local"):
        linhas.insert(0, x["fonte"])
    data = f"<b>{data_longa(x['inicio'], x.get('fim'))}</b>" if x.get("inicio") else ""
    return (f'<section class="q unica">{ANEIS}<div class="folha"><div class="selo"><i></i><b>{e(x["rotulo"])}</b></div><h1>{e(x["nome"])}</h1>'
            f'<div class="dados">{data}{"<br>".join(e(v) for v in linhas if v)}</div>{pe(quando)}</div></section>')


def quadro_resumo(itens, total, periodo, quando, hoje):
    com_data = {x["inicio"][:7] for x in itens if x.get("inicio")}
    meses = [(hoje.year + (hoje.month - 1 + i) // 12, (hoje.month - 1 + i) % 12 + 1) for i in range(12)]  # os próximos 12 meses
    faixa = "".join(f'<u class="{"tem" if f"{a}-{m:02d}" in com_data else ""}">{MESES[m - 1][:3]}</u>' for a, m in meses)
    linhas = "".join(f'<div class="lin" data-n="{x["n"]}">{f"<b>{data_curta(x["inicio"], x.get("fim"), hoje) if x.get("inicio") else "sem data"}</b>" if com_data else ""}<div><strong>{e(x["nome"])}</strong>'
                     f'<small>{e(", ".join(v for v in (x.get("local"), x["n"] > 1 and f"{x["n"]} notícias" or None) if v) or x["fonte"])}</small></div></div>' for x in itens)
    return (f'<section class="q resumo"><div class="topo"><b>Resumo da {e(periodo)}</b><span>{e(quando)}</span></div><h1>{total} novidades</h1>'
            + (f'<div class="ano">{faixa}</div>' if any(f"{a}-{m:02d}" in com_data for a, m in meses) else "")
            + f'<div>{linhas}<div class="mais" data-fora="0" hidden></div></div>{pe("farodemanda.com.br")}</section>')


def pe(direita):
    return f'<div class="pe"><span>{LOGO}Faro Demanda</span><span>{e(direita)}</span></div>'


def chrome():
    for c in ("google-chrome", "google-chrome-stable", "chromium", "chrome"):
        if shutil.which(c):
            return shutil.which(c)
    c = os.path.join(os.environ.get("PROGRAMFILES", ""), "Google", "Chrome", "Application", "chrome.exe")
    return c if os.path.exists(c) else None


def gerar(quadro):
    """PNG quadrado do quadro (HTML), ou None se algo falhar."""
    nav = chrome()
    if not quadro or not nav:
        return None
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            shutil.copy(os.path.join(AQUI, "host-grotesk.woff2"), d)
            with open(os.path.join(AQUI, "modelo.html"), encoding="utf-8") as f:
                pagina = f.read().replace("__QUADRO__", quadro)
            with open(os.path.join(d, "q.html"), "w", encoding="utf-8") as f:
                f.write(pagina)
            png = os.path.join(d, "q.png")
            subprocess.run([nav, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1", f"--window-size={LADO},{LADO}",
                            "--virtual-time-budget=3000", f"--user-data-dir={os.path.join(d, 'perfil')}", f"--screenshot={png}", "file:///" + os.path.join(d, "q.html").replace("\\", "/").lstrip("/")],
                           timeout=40, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           env={k: v for k, v in os.environ.items() if not re.search(r"TOKEN|KEY|SECRET|GREENAPI|WHATSAPP|PHONE", k)})  # o navegador não precisa ver segredo
            with open(png, "rb") as f:
                b = f.read()
        return b if b[:4] == b"\x89PNG" and (int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")) == (LADO, LADO) else None
    except Exception as erro:  # noqa: BLE001
        print(f"Imagem: não saiu ({type(erro).__name__}); a mensagem vai só com o texto.")
        return None
