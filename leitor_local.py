"""Lê, no computador de Pedro, as fontes que recusam o servidor do GitHub, e publica o resultado em estado/ para a agenda juntar.

Roda pela Tarefa Agendada do Windows "Faro leitor local", numa cópia própria do repositório. Mesmas regras dos outros leitores: só página
pública que o robots.txt permite, nome do robô declarado e parada no primeiro 403. Fonte que o robots.txt proíbe não entra aqui.

  python leitor_local.py          lê e publica
  python leitor_local.py --teste  lê e grava, sem commit nem push
"""
import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
FORA = os.path.join(os.path.expanduser("~"), ".faro-leitor")  # cache e registro fora do repositório (o Python da loja desvia o AppData)
ROBO = "RadarEventos/1.0 (+https://github.com/PedroWallas/radar-eventos-alertas)"


def git(*args):
    r = subprocess.run(["git", "-C", AQUI, *args], capture_output=True, text=True, timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        print("git", *args, "->", r.stderr.strip()[:200])
    return r.returncode == 0


def gravar(nome, chave, lista):
    saida = os.path.join(AQUI, "estado", nome)
    with open(saida, "w", encoding="utf-8", newline="\n") as f:  # um item por linha: o Git guarda só o que mudou
        f.write('{"geradoEm":' + json.dumps(datetime.now(timezone.utc).isoformat(timespec="seconds")) + f',"{chave}":[\n')
        f.write(",\n".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in lista) + "\n]}\n")
    return "estado/" + nome


def sesc(P):
    guardado = os.path.join(FORA, "paginas.json")
    cache = P.F.carregar(guardado, {})
    eventos = sorted((e for e in P.sesc(cache, False) if e and e["fim"] >= P.HOJE), key=lambda e: (e["inicio"], e["url"]))
    with open(guardado, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)
    print("sesc:", len(eventos), "atividades;", len(cache), "páginas conhecidas")
    return gravar("sesc.json", "eventos", eventos) if eventos else None


def interlagos():
    """Agenda oficial do Autódromo de Interlagos (pedido de Pedro, 16/12/2026): a prefeitura devolve 403 ao GitHub e abre daqui.
    Robô declarado, uma página a cada 3 h. O robots.txt da prefeitura responde 403, o que pela RFC 9309 vale como sem restrição."""
    import fontes as FT
    f = next(x for x in FT.FONTES if x["id"] == "interlagos")
    try:
        with urllib.request.urlopen(urllib.request.Request(f["url"], headers={"User-Agent": ROBO}), timeout=30) as r:
            itens = FT.extrair_interlagos_agenda(f, r.read(4_000_000).decode("utf-8", "ignore"))
    except Exception as e:  # noqa: BLE001 - para no primeiro erro (403, 429): tenta de novo na próxima rodada
        print("interlagos: erro", e)
        return None
    print("interlagos:", len(itens), "eventos")
    return gravar("interlagos.json", "itens", itens) if itens else None


def main():
    os.makedirs(FORA, exist_ok=True)
    sys.stdout = sys.stderr = open(os.path.join(FORA, "ultima-rodada.log"), "w", encoding="utf-8", buffering=1)  # pythonw não tem tela
    teste = "--teste" in sys.argv
    print("início", datetime.now().isoformat(timespec="seconds"))
    if not teste:
        git("pull", "--rebase", "--autostash")
    sys.path.insert(0, AQUI)
    import agenda_pequenos as P

    publicados = [x for x in (sesc(P), interlagos()) if x]
    if not publicados:
        return 1  # não apaga o que já foi publicado
    if teste:
        return 0
    git("add", *publicados)
    git("commit", "-m", f"leitor local: atualiza {datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}")
    for _ in range(3):
        if git("pull", "--rebase", "--autostash") and git("push"):
            print("publicado")
            return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
