"""Teste da agenda do estado (agenda.py): datas, lugar, repetidos e temporadas. Sem rede: python ferramentas/testar_agenda.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import agenda as A  # noqa: E402
import agenda_fontes as F  # noqa: E402

assert F.datas_texto("01, 03, 09, 11, 23 e 25 de Julho de 2027") == ["2027-07-01", "2027-07-03", "2027-07-09", "2027-07-11", "2027-07-23", "2027-07-25"]
assert F.datas_texto("30 de outubro a 1º de novembro de 2026") == ["2026-10-30", "2026-10-31", "2026-11-01"]
assert F.datas_texto("19 a 22 de novembro de 2026")[-1] == "2026-11-22" and F.datas_texto("Múltiplas datas") == []
assert F.fim_ld({"startDate": "2027-04-10T22:00:00-03:00", "endDate": "2027-04-11T04:00:00-03:00"}) == "2027-04-10"  # acaba de madrugada: um dia só
assert F.fim_ld({"startDate": "2027-04-10T10:00", "endDate": "2027-04-11T20:00"}) == "2027-04-11" and F.fim_ld({"startDate": "2027-04-10", "endDate": "2027-04-12"}) == "2027-04-12"
t = F.ev_ticketmaster("https://x.test", "STARSHIP featuring Mickey Thomas | São Paulo | 13/05/2027", "13 de Maio de 2027", "", {"local": "Espaço Unimed"})
assert t["nome"] == "STARSHIP featuring Mickey Thomas" and t["inicio"] == t["fim"] == "2027-05-13" and F.ev_ticketmaster("u", "X Tour", "Múltiplas datas", "", {}) is None
assert F.ev("Zoológico de São Paulo", "2027-01-01") is None

assert A.rua("R. Augusta, 2.075 - Cerqueira César") == "Rua Augusta 2075" and A.rua("Alameda Lorena 1501 Jardim Paulista") == "Alameda Lorena 1501"
assert A.municipio("São Paulo - SP") == A.CAPITAL and A.municipio("Parque São Jorge") is None and A.cidade_no_texto("53ª Festa do Peão de Tabapuã") == "Tabapuã"
nome = {i: n for i, n, *_ in A.DIST}
assert nome[A.dentro(A.DIST, -23.5275, -46.6783)] == "Barra Funda" and A.dentro(A.MUN, -22.9, -43.2) is None

A.nominatim = lambda q: (-23.5275, -46.6783, "Barra Funda") if "Matarazzo" in q else None
lug = {}
e = {"nome": "X", "inicio": "2027-01-01", "fim": "2027-01-01", "local": "Audio", "endereco": "Av. Francisco Matarazzo, 694", "cidade": "São Paulo"}
assert A.localizar(e, lug, [9]) and nome[e["d"]] == "Barra Funda" and e["b"] == "Barra Funda"
assert not A.localizar({"nome": "X", "local": "Audio"}, {}, [9])  # sem cidade nem endereço: não chuta
assert not A.localizar({"nome": "X", "local": "Sapucaí", "cidade": "Rio de Janeiro"}, {}, [9])
c = {"nome": "Corrida", "cidade": "Assis", "uf": "SP"}
assert A.localizar(c, {}, [9]) and c["aprox"] and c["lat"]
k = {"nome": "Corrida", "cidade": "São Paulo", "uf": "SP"}
assert A.localizar(k, {}, [9]) and "lat" not in k and "d" not in k  # na capital, sem endereço, fica fora do mapa

b = lambda n, i="2027-07-01", f=None, **x: {"nome": n, "inicio": i, "fim": f or i, "m": A.CAPITAL, "fonte": x.pop("fonte", "a"), **x}  # noqa: E731
j = A.juntar([b("Sandy e Junior: Nada É Por Acaso", aprox=1), b("Sandy & Junior - Nada é por acaso", fonte="b", d="d6", publico=40000), b("Roberto Carlos")])
assert len(j) == 2 and j[0]["fontes"] == ["a", "b"] and j[0]["d"] == "d6" and "aprox" not in j[0]
t = A.temporadas([dict(b(f"Museu Dream Car {d:02}/12", f"2026-12-{d:02}", local="Dream Car"), fontes=["a"]) for d in range(1, 9)] + [dict(b("Show único"), fontes=["a"])])
assert len(t) == 2 and t[0]["nome"] == "Museu Dream Car" and len(t[0]["dias"]) == 8 and t[0]["fim"] == "2026-12-08"
assert A.grande(dict(b("Show", local="Nubank Parque"), fontes=["uhuu"])) and not A.grande(dict(b("Pagode", local="Bar do Zé"), fontes=["clubedoingresso"]))
s = A.juntar([A.arrumar(b(n, "2027-02-05", local="Sambódromo do Anhembi - Mesas e Cadeiras")) for n in ("Carnaval de São Paulo 2027 - Mesas e Cadeiras", "Camarote Nota 10 - Especial - Sexta", "Carnaval de São Paulo 2027 - Arquibancadas")])
assert len(s) == 1 and s[0]["nome"] == "Carnaval 2027: desfile das escolas de samba"
# Nubank Parque: data no corpo ("Data:" + ano por extenso) ou, sem ela, o cabeçalho "dia da semana," + "dd/mm"
n = F.pagina_nubank("https://nubankparque.com/titas/", "<title>TITÃS - Nubank Parque</title><h1>TITÃS</h1><span>sábado,</span><span>07/08</span><p>Venda Geral</p><p>:</p><p>17/12</p><p>Data:</p><p>07 de agosto de 2027</p>")
assert n[0]["nome"] == "Titãs" and n[0]["inicio"] == "2027-08-07" and n[0]["local"] == "Nubank Parque"
r = F.pagina_nubank("u", "<title>RUSH – Nubank Parque</title><b>RUSH</b><i>domingo,</i><i>24/01</i><b>&amp;</b><i>terça,</i><i>26/01</i><p>Data:</p><p>24/01/2027</p>")
assert r[0]["nome"] == "Rush" and r[0]["inicio"][5:] == "01-24" and r[0]["dias"][1][5:] == "01-26"
assert F.ano_pelo_dia("sex", 10, 17) == "2025-10-17" and F.ano_pelo_dia("sab", 8, 7) == "2027-08-07" and F.ano_pelo_dia("dom", 12, 21) == "2025-12-21"
assert F.pagina_nubank("u", "<title>PALMEIRAS X RB BRAGANTINO - Nubank Parque</title><i>sexta,</i><i>15/10</i>") == []
assert F.pagina_nubank("u", "<title>Sobre a arena - Nubank Parque</title><p>Quem somos</p>") == []
print("agenda: ok")
