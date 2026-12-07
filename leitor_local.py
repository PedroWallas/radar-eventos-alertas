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
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
FORA = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "FaroLeitor")  # cache e registro ficam fora do repositório


def git(*args):
    r = subprocess.run(["git", "-C", AQUI, *args], capture_output=True, text=True, timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        print("git", *args, "->", r.stderr.strip()[:200])
    return r.returncode == 0


def main():
    os.makedirs(FORA, exist_ok=True)
    sys.stdout = sys.stderr = open(os.path.join(FORA, "ultima-rodada.log"), "w", encoding="utf-8", buffering=1)  # pythonw não tem tela
    teste = "--teste" in sys.argv
    print("início", datetime.now().isoformat(timespec="seconds"))
    if not teste:
        git("pull", "--rebase", "--autostash")
    sys.path.insert(0, AQUI)
    import agenda_pequenos as P

    guardado = os.path.join(FORA, "paginas.json")
    cache = P.F.carregar(guardado, {})
    eventos = sorted((e for e in P.sesc(cache, False) if e and e["fim"] >= P.HOJE), key=lambda e: (e["inicio"], e["url"]))
    with open(guardado, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)
    print("sesc:", len(eventos), "atividades;", len(cache), "páginas conhecidas")
    if not eventos:
        return 1  # não apaga o que já foi publicado
    saida = os.path.join(AQUI, "estado", "sesc.json")
    with open(saida, "w", encoding="utf-8", newline="\n") as f:  # um evento por linha: o Git guarda só o que mudou
        f.write('{"geradoEm":' + json.dumps(datetime.now(timezone.utc).isoformat(timespec="seconds")) + ',"eventos":[\n')
        f.write(",\n".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in eventos) + "\n]}\n")
    if teste:
        return 0
    git("add", "estado/sesc.json")
    git("commit", "-m", f"sesc: atualiza {datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}")
    for _ in range(3):
        if git("pull", "--rebase", "--autostash") and git("push"):
            print("publicado")
            return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
