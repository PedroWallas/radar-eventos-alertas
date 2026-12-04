"""Teste das notícias da cidade (cidade.py) e dos leitores de eventos pequenos (agenda_pequenos.py). Sem rede: python ferramentas/testar_cidade.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import agenda as A  # noqa: E402
import agenda_pequenos as P  # noqa: E402
import cidade as C  # noqa: E402

# entra: evento pequeno, de empresa, transporte, tempo e abertura em São Paulo
assert C.aceita("GambiConf: conheça o evento de tecnologia com projetos inusitados em SP", False)
assert "empresa" in C.aceita("Summit reúne 300 executivos do varejo em São Paulo", False)
assert "transporte" in C.aceita("Metrô de São Paulo tem operação 24 horas para o Primavera Sound", False)
assert "tempo" in C.aceita("Defesa Civil de SP mantém alerta para chuvas até domingo", False)
assert C.aceita("Feira de artesanato movimenta Praça Benedito Calixto", True) and not C.aceita("Feira de artesanato movimenta a praça", False)  # só vale sem cidade em jornal da cidade
# não entra: crime, política, outro lugar e notícia sem assunto
for t in ("Homem é preso após assalto a show em São Paulo", "Deputado critica feira em São Paulo", "Toffoli dá 5 dias a governo e Congresso em São Paulo", "Morro de São Paulo recebe Festival da Primavera", "Festival de jazz em Curitiba", "VÍDEO: Micro-ônibus pega fogo em Belém (PA)", "Jovem paulistano aprende a tocar sozinho"):
    assert not C.aceita(t, False), t
assert C.lugar("Época abre pop-up na Faria Lima") == "Faria Lima" and C.lugar("Oba inaugura loja em Campinas") == "Campinas" and C.lugar("Simpósio de saúde em São Paulo") == ""

# eventos pequenos: só presencial, com duração de evento, e sem WhatsApp
assert P.presencial("Webinar de vendas", "2027-01-10", None) is None and P.presencial("Semana de provas UNIP", "2027-01-10", None) is None and P.presencial("Inscrição do ano", "2027-01-01", "2027-12-31") is None
assert P.presencial("Meetup de dados", "2027-01-10", None, cidade="São Paulo")["cidade"] == "São Paulo"
assert list(P.objetos('x {"id":"1","n":{"a":"}"}} y {"id":"2"}', '{"id":"')) == [{"id": "1", "n": {"a": "}"}}, {"id": "2"}]
e3 = {"@type": "Event", "name": "Congresso de Dados", "startDate": "2027-03-01T :00", "endDate": "2027-03-03T", "location": {"name": "USP", "address": {"addressLocality": "São Paulo", "addressRegion": "São Paulo"}}}
assert P.pagina_even3("u", e3)["fim"] == "2027-03-03" and P.pagina_even3("u", {**e3, "location": {"name": "X", "address": {"addressRegion": "Bahia"}}}) is None
assert not A.grande({"nome": "Meetup", "local": "Vibra São Paulo", "fontes": ["luma", "doity"], "publico": 9000}) and A.grande({"nome": "Show", "local": "Vibra São Paulo", "fontes": ["luma", "uhuu"]})
lug = {}
e = {"nome": "X", "inicio": "2027-01-01", "fim": "2027-01-01", "local": "MIS", "cidade": "São Paulo", "pos": [-23.5728, -46.6760]}
assert A.localizar(e, lug, [0]) and e["lat"] == -23.5728 and "pos" not in e and "aprox" not in e  # coordenada dada pela fonte dispensa a busca de endereço
print("cidade e eventos pequenos: ok")
