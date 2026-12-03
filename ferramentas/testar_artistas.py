"""Teste das buscas por artista (só registro, sem aviso no celular). Sem rede: python ferramentas/testar_artistas.py"""
import os
import sys
import tempfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import monitor as m  # noqa: E402

for titulo, artista in [
    ("Xuxa abre venda de ingressos para show em Recife - G1", "Xuxa"),
    ("Sandy & Junior esgotam pré-venda de seis shows - Terra", "Sandy e Junior"),
    ("Jão anuncia data extra em São Paulo", "Jão"),
    ("Turnê do Rush no Brasil: veja setores", "Rush"),
]:
    assert m.fala_da_venda(titulo, artista), titulo
for titulo, artista in [
    ("Xuxa celebra aniversário da filha - Ingresso.com", "Xuxa"),  # o assunto não é venda, só o nome do site
    ("Crush: ingressos para a peça estão à venda", "Rush"),  # nome no meio de outra palavra
    ("Ingressos para o show do Coldplay esgotam", "Xuxa"),
]:
    assert not m.fala_da_venda(titulo, artista), titulo

# Execução completa com rede e envio simulados: a busca geral avisa primeiro; a do artista só registra, sem card e sem mensagem
agora, enviados = datetime.now(timezone.utc), []
GERAL = "Rush anuncia show extra no Allianz Parque e abre venda de ingressos"


def buscar(c):
    def it(t):
        return {"titulo": t + " - Jornal", "link": "https://x.test", "fonte": "Jornal", "pub": agora, "busca": c}
    if c == m.BUSCAS["a"][0]:
        return [it(GERAL)]
    if c == m.consulta_artista("Rush"):
        return [it(GERAL), it("Rush esgota ingressos em Curitiba e Porto Alegre"), it("Rush lança disco ao vivo")]
    return []


with tempfile.TemporaryDirectory() as d:
    m.VISTOS, m.ALERTAS, m.AGENDA_NOVOS = (os.path.join(d, x) for x in ("v.json", "a.json", "n.json"))
    m.salvar(m.VISTOS, {"chaves": [], "iniciado": True})
    m.buscar, m.resolver_link, m.enviar = buscar, lambda t: {}, lambda t: enviados.append(t) or True
    m.time.sleep = lambda s: None
    os.environ["GRUPO"] = "a"
    sys.modules["fontes"] = None  # sem as fontes oficiais, que usam rede
    m.main()
    al = m.carregar(m.ALERTAS, [])
    assert [(a["titulo"], a["prioridade"], a.get("artista"), a.get("anuncio")) for a in al] == [
        (GERAL, "ALTO", None, True), ("Rush esgota ingressos em Curitiba e Porto Alegre", "REGISTRO", "Rush", None)], al
    assert len(enviados) == 1 and "Curitiba" not in enviados[0]
    os.environ["GRUPO"] = "b"
    m.BUSCAS["b"] = ["x"]
    m.main()
    assert len(m.carregar(m.ALERTAS, [])) == 2

print("artistas: ok")
