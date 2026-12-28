"""Link curto do Faro nas mensagens e busca da matéria no site do jornal. Sem rede (GitHub de mentira numa pasta): python ferramentas/testar_link_curto.py"""
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monitor as m  # noqa: E402

pasta = tempfile.mkdtemp()
git = lambda *a, onde=pasta: subprocess.run(["git", *a], cwd=onde, capture_output=True, text=True, check=True).stdout  # noqa: E731
git("init", "-q", "--bare", "-b", "main", "origem.git")
for casa in ("runner", "outro"):
    git("clone", "-q", "origem.git", casa)
    git("config", "user.name", "t", onde=f"{pasta}/{casa}")
    git("config", "user.email", "t@t", onde=f"{pasta}/{casa}")
    if casa == "runner":
        Path(pasta, casa, "estado").mkdir()
        Path(pasta, casa, "estado", "vistos.json").write_text("{}")
        git("checkout", "-q", "-B", "main", onde=f"{pasta}/{casa}")
        git("add", ".", onde=f"{pasta}/{casa}")
        git("commit", "-qm", "inicio", onde=f"{pasta}/{casa}")
        git("push", "-qu", "origin", "main", onde=f"{pasta}/{casa}")

m.AQUI, m.LINKS, m.TESTE = f"{pasta}/runner", f"{pasta}/runner/estado/links", False
m.CARDS_FARO.clear()
m.time.sleep = lambda s: None
G = "https://news.google.com/rss/articles/" + "x" * 200
n = lambda titulo, **k: {"titulo": titulo, "prioridade": "ALTO", "rotulo": "🎤 Grande evento anunciado", "fonte": "g1", "link": G, **k}  # noqa: E731
quando = datetime(2026, 12, 28, 10, 0, tzinfo=m.SP_TZ)
manda = lambda *itens: "\n".join(m.montar_mensagens(list(itens), quando))  # noqa: E731
no_github = lambda: git("ls-tree", "-r", "--name-only", "main", "estado/links", onde=f"{pasta}/origem.git").split()  # noqa: E731

# desligado (padrão): o link de sempre, e nada é gravado
os.environ.pop("LINK_CURTO", None)
assert G in manda(n("Banda Y anuncia show no Allianz Parque")) and not Path(m.LINKS).exists()

# ligado: a mensagem leva o curto, e o arquivo já está no GitHub quando ela fica pronta, mesmo com outra rotina gravando no meio
os.environ["LINK_CURTO"] = "1"
Path(pasta, "runner", "estado", "vistos.json").write_text('{"no meio": 1}')
git("pull", "-q", onde=f"{pasta}/outro")
Path(pasta, "outro", "cidade.json").write_text("{}")
git("add", ".", onde=f"{pasta}/outro")
git("commit", "-qm", "cidade", onde=f"{pasta}/outro")
git("push", "-q", onde=f"{pasta}/outro")
cod = m.codigo_curto(G)
t = manda(n("Banda Y anuncia show no Allianz Parque"))
assert f"https://farodemanda.com.br/n/{cod}" in t and "google" not in t, t
assert no_github() == [f"estado/links/{cod}"] and git("show", f"main:estado/links/{cod}", onde=f"{pasta}/origem.git").strip() == G
assert Path(pasta, "runner", "estado", "vistos.json").read_text() == '{"no meio": 1}'  # o estado da rodada continua lá

# o link do jornal também vira curto; crítico idem; notícia de evento com card segue com o link do card
t = manda(n("Banda Z anuncia show no Allianz Parque", linkReal="https://g1.globo.com/z"), n("Megashow na Paulista confirmado", prioridade="CRITICO", link="https://g1.globo.com/critico"))
assert "g1.globo.com" not in t and t.count("farodemanda.com.br/n/") == 2 and len(no_github()) == 3, t
m.CARDS_FARO["the town"] = {"id": "the-town-2027", "nome": "The Town 2027", "inicio": "2027-09-06", "fim": "2027-09-14"}
assert "/evento?id=the-town-2027" in manda(n("The Town 2027 abre venda de ingressos", link="https://g1.globo.com/tt")) and len(no_github()) == 3

# código já usado por outro endereço: não troca o destino do antigo, usa um código maior
outra = "https://g1.globo.com/colide"
Path(m.LINKS, m.codigo_curto(outra)).write_text("https://exemplo.test/antigo\n")
assert f"/n/{m.codigo_curto(outra, 9)}" in manda(n("Banda W anuncia show no Allianz Parque", link=outra))

# GitHub fora: a mensagem sai com o link da matéria; quando ele volta, o curto também
git("remote", "set-url", "origin", f"{pasta}/nao-existe.git", onde=m.AQUI)
fora = "https://g1.globo.com/fora"
for _ in range(2):  # a segunda tentativa acha o arquivo gravado aqui, que ainda não subiu
    assert fora in manda(n("Banda V anuncia show no Allianz Parque", link=fora))
git("remote", "set-url", "origin", f"{pasta}/origem.git", onde=m.AQUI)
assert f"/n/{m.codigo_curto(fora)}" in manda(n("Banda V anuncia show no Allianz Parque", link=fora))

# busca no site do jornal: só título parecido e do mesmo site
post = lambda titulo, link: {"title": {"rendered": titulo}, "link": link}  # noqa: E731
acha = lambda *p: m.escolher_no_site("Big Thief confirma primeiro show no Brasil para maio de 2027", "https://www.jornal.test", list(p))  # noqa: E731
certo = "https://jornal.test/big-thief"
assert acha(post("Outra banda anuncia turnê", "https://jornal.test/o"), post("Big Thief confirma primeiro show no Brasil para maio de 2027", certo)) == {"linkReal": certo}
assert acha(post("Big Thief confirma primeiro show no Brasil para maio de 2027", "https://golpe.test/x")) == {}
assert acha(post("Big Thief lança disco", certo)) == {} and acha() == {}
assert m.link_no_site("x", "https://www.instagram.com") == {} and m.link_no_site("x", "") == {}
print("OK: link curto")
