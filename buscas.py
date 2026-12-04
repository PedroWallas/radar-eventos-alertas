# Lista de buscas do monitor. Cada busca vira uma consulta no Google Notícias
# (últimas 48h, Brasil, português). Para incluir uma busca nova, adicione uma
# linha no grupo certo. Grupo "sempre" roda em toda execução; os demais se
# revezam (cada um roda a cada 5 execuções, ou seja, a cada ~50 min).

BUSCAS = {
    # Megashow da Paulista e eventos sem data que precisam de atenção imediata
    "sempre": [
        "megashow Avenida Paulista",
        "show gratuito Avenida Paulista",
        "Ricardo Nunes megashow",
        "Prefeitura de São Paulo show internacional gratuito",
        "Live Nation Avenida Paulista",
        "anuncia show em São Paulo",
        "anuncia show no Brasil 2027",
        "show único no Brasil São Paulo",
        "anuncia turnê Brasil",
        "confirma show São Paulo 2027",
        "anunciado festival São Paulo line-up",
        # Rupturas que derrubam ou deslocam a demanda (viram alerta "ruptura", só registro, sem aviso no celular)
        "greve metrô São Paulo",
        "greve CPTM ônibus São Paulo",
        "enchente alagamento São Paulo",
        "apagão falta de energia São Paulo",
        "protesto bloqueio Avenida Paulista",
        "greve aeroporto Guarulhos Congonhas",
    ],
    # Shows, festivais e casas de show
    "a": [
        "show MorumBIS 2027",
        "show Allianz Parque 2027",
        "show Nubank Parque",
        "show Mercado Livre Arena Pacaembu",
        "show Neo Química Arena 2027",
        "festival Interlagos 2027",
        "Arena São Paulo shows Center Norte",
        "show Vibra São Paulo 2027",
        "show Suhai Music Hall",
        "show Espaço Unimed 2027",
        "show Tokio Marine Hall",
        "anuncia turnê no Brasil 2027",
        "anuncia turnê no Brasil 2028",
        "data extra show São Paulo",
        "ingressos à venda show São Paulo",
        "pré-venda ingressos São Paulo show",
        "Ticketmaster Brasil anuncia show",
        "Eventim show São Paulo",
        "T4F anuncia show",
        "Live Nation Brasil anuncia",
        "30e anuncia show",
        "Lollapalooza Brasil 2028",
        "The Town 2027 line-up",
        "Primavera Sound São Paulo 2027",
        "festival São Paulo 2027",
        "shows internacionais 2027 agenda Brasil",
    ],
    # Feiras, congressos e eventos corporativos
    "b": [
        "feira São Paulo Expo 2027",
        "Expo Center Norte 2027 feira",
        "Distrito Anhembi 2027 evento",
        "Transamerica Expo Center 2027",
        "congresso internacional São Paulo 2027",
        "feira de negócios São Paulo 2027",
        "Bienal do Livro São Paulo 2028",
        "Fenatran 2028",
        "Hospitalar 2027",
        "APAS Show 2027",
        "CCXP 2027",
        "gamescom latam 2027",
        "Brasil Game Show 2027",
        "São Paulo Innovation Week 2027",
        "GP São Paulo Fórmula 1 2028",
        "NFL jogo São Paulo 2027",
        "NBA jogo Brasil São Paulo",
        "Stock Car Interlagos 2027",
        "Porsche Fest Interlagos",
    ],
    # Hotelaria, turismo e parcerias (prioridade comercial da Apê)
    "c": [
        "feira de hotelaria São Paulo",
        "Equipotel 2027",
        "ABAV Expo 2027",
        "WTM Latin America 2027",
        "FOHB evento hotelaria",
        "ABIH São Paulo evento",
        "congresso de hotelaria 2027",
        "evento de turismo São Paulo 2027",
        "agências de viagem evento São Paulo",
        "Conotel 2027",
        "hospitalidade feira 2027",
        "aeroporto de Guarulhos parceria hotel",
        "aeroporto de Congonhas novas rotas",
        "Avenida Paulista evento 2027",
        "calendário de eventos São Paulo 2027",
        "feriado prolongado São Paulo 2027",
        "Virada Cultural 2027",
        "Parada LGBT São Paulo 2027",
        "Parada do Orgulho LGBT 2028 São Paulo",
        "Marcha para Jesus 2027 São Paulo",
        "Réveillon Avenida Paulista 2027",
        "São Silvestre 2027",
        "Salão do Automóvel 2027",
        "Anime Friends 2027",
        "Festival do Japão 2027",
        "CCXP 2027 datas",
        "Lollapalooza Brasil 2028",
    ],
    # Interior, litoral e Grande São Paulo
    "d": [
        "Festa do Peão de Barretos 2027", "rodeio 2027 interior de São Paulo", "festa do peão 2027 shows anuncia", "Jaguariúna Rodeo Festival 2027",
        "Ribeirão Rodeo Music 2027", "João Rock 2027", "Agrishow 2027", "Expoflora 2027", "Festa do Peão de Americana 2027", "Limeira Rodeo Music",
        "show Campinas 2027", "show Ribeirão Preto 2027", "show São José do Rio Preto 2027", "show Sorocaba 2027", "show São José dos Campos 2027",
        "show Santos 2027", "show Bauru 2027", "show Piracicaba 2027", "show Jundiaí 2027", "show Guarulhos 2027", "show São Bernardo do Campo 2027",
        "show Santo André 2027", "show Osasco Barueri 2027", "festival Campinas 2027", "festival Ilhabela São Sebastião 2027", "Festival de Inverno Campos do Jordão 2027",
        "Campos do Jordão evento 2027", "Aparecida romaria evento 2027", "Réveillon litoral paulista shows", "Carnaval 2027 interior de São Paulo", "feira de negócios Campinas 2027",
        "congresso Ribeirão Preto 2027", "Hopi Hari evento 2027", "Guarujá Praia Grande show verão", "aniversário da cidade shows 2027 prefeitura SP",
    ],
    # Outros tipos de evento que enchem: luta, esporte, humor, religioso, geek, infantil, gastronomia
    "e": [
        "Fight Music Show São Paulo", "UFC São Paulo 2027", "boxe luta evento São Paulo 2027", "Jungle Fight São Paulo", "Spaten Fight Night",
        "maratona São Paulo 2027", "meia maratona São Paulo 2027", "Ironman São Paulo 2027", "triathlon Santos 2027", "final campeonato São Paulo 2027 ingressos",
        "Copa do Mundo Feminina 2027 São Paulo", "basquete vôlei mundial São Paulo 2027", "tênis torneio São Paulo 2027", "Fórmula E São Paulo 2027", "WEC 6 Horas de São Paulo 2027",
        "stand-up comedy São Paulo 2027", "musical estreia São Paulo 2027", "Cirque du Soleil São Paulo", "Disney On Ice São Paulo 2027", "exposição imersiva São Paulo estreia",
        "congresso evangélico São Paulo 2027", "show gospel São Paulo 2027", "evento católico São Paulo 2027", "convenção geek anime São Paulo 2027", "campeonato e-sports São Paulo 2027",
        "festival gastronômico São Paulo 2027", "festival cerveja vinho São Paulo 2027", "Oktoberfest São Paulo", "Carnaval São Paulo 2027 blocos", "Carnaval Sambódromo Anhembi 2027",
        "festival música eletrônica São Paulo 2027", "k-pop show São Paulo 2027", "festival sertanejo São Paulo 2027", "show rap trap São Paulo 2027", "festa junina São Paulo 2027", "vestibular concurso prova São Paulo 2027 data",
    ],
}

# Shows e festivais já anunciados que o Faro acompanha: uma busca por nome, só sobre ingresso e turnê.
# Rodam junto com o grupo "a" (~30 min) e viram só registro: não mandam mensagem no celular nem criam card.
# Show novo: adicione o nome como sai no jornal ("e" no lugar de "&"). Show que já passou: apague a linha.
ARTISTAS = [
    "Deep Purple", "Ed Sheeran", "Maurício Manieri", "Claudia Leitte", "Slayer", "Lionel Richie", "Anyma", "Livinho",
    "RuPaul", "Rush", "Saint Levant", "Ney Matogrosso", "The Jacksons", "Pitbull", "Karol G", "Foo Fighters",
    "Jack Johnson", "Placebo", "Laura Pausini", "Rhapsody", "Xuxa", "Ludovico Einaudi", "Motionless In White",
    "Ivete Sangalo", "Cavalera", "U2", "Jão", "Jungle", "Louis Tomlinson", "Pixies", "Slash", "Till Lindemann",
    "Zé Neto e Cristiano", "Simple Plan", "Tarja", "Capital Inicial", "Sandy e Junior", "Hilary Duff",
    "Tomorrowland Brasil", "C6 Fest",
    "Bon Jovi", "Faith No More", "Within Temptation", "Andrea Bocelli", "Black Eyed Peas", "Nômade Festival", "Bangers Open Air", "Architects", "Dave Matthews Band", "BABYMONSTER",
    "Lauryn Hill", "Luan Santana", "Djavan", "Luísa Sonza", "Starship", "Stewart Copeland", "Fight Music Show", "Epica", "Arch Enemy", "Best of Blues and Rock",
]
# O que a manchete precisa ter, além do nome, para contar a história da venda (minúsculas, sem acento)
VENDA = [
    "ingresso", "esgot", "pre-venda", "pre venda", "venda geral", "a venda", "vendas", "sold out", "data extra", "datas extras",
    "show extra", "shows extras", "nova data", "novas datas", "turne", "adiad", "adia ", "cancel",
]

# Palavras que definem a prioridade do alerta (minúsculas, sem acento).
# Regra geral: só vai para o celular o que pode mexer na demanda das unidades
# em São Paulo (e Santos). O resto fica só registrado para o Claude revisar no Radar.
CRITICO = [
    "megashow", "show gratuito na avenida paulista", "show gratuito na paulista",
    "show internacional gratuito",
]
# Casas e espaços que enchem hotel (estádios, arenas, autódromo, grandes casas)
GRANDES_LOCAIS = [
    "morumbis", "morumbi", "allianz parque", "nubank parque", "pacaembu",
    "interlagos", "neo quimica arena", "arena sao paulo", "autodromo",
    "vibra sao paulo", "espaco unimed", "suhai music hall", "tokio marine hall",
    "anhembi", "sambodromo",
]
# Pavilhões de feira e congresso
PAVILHOES = [
    "sao paulo expo", "expo center norte", "anhembi", "transamerica expo",
    "pro magno", "frei caneca", "wtc events", "world trade center sao paulo",
    "centro de convencoes", "bienal do ibirapuera", "pavilhao da bienal",
]
# Eventos que já acompanhamos: valem mesmo sem "São Paulo" no título
EVENTOS_SP = [
    "the town", "lollapalooza", "primavera sound", "ccxp", "gamescom latam",
    "brasil game show", "apas show", "hospitalar", "equipotel", "conotel",
    "wtm latin america", "abav expo", "fenatran", "bienal do livro de sao paulo",
    "bienal internacional do livro", "parada lgbt", "parada do orgulho",
    "marcha para jesus", "virada cultural", "sao silvestre", "anime friends",
    "festival do japao", "innovation week", "gp sao paulo", "gp de sao paulo",
    "grande premio de sao paulo", "stock car", "tattoo week", "salao do automovel de sao paulo",
    "megashow", "fight music show", "nomade festival", "tomorrowland brasil", "joao rock", "festa do peao de barretos", "agrishow", "expoflora", "jaguariuna rodeo", "ribeirao rodeo",
]
HOTELARIA = [
    "hotelaria", "hoteleir", "hospedagem", "hoteis", "hotel",
]
# Hotelaria só interessa quando fala de demanda/ocupação/preço na cidade
DEMANDA = [
    "ocupacao", "taxa de ocupacao", "diaria media", "diarias", "revpar", "lotad",
    "lotacao", "demanda", "movimentar", "impacto economico", "turistas", "procura por hospedagem",
]
COMERCIAL = [
    "feira", "congresso", "convencao", "summit", "rodada de negocios", "expositor",
    "bienal", "salao", "game show",
]
EVENTO = [
    "show", "turne", "festival", "ingresso", "pre-venda", "line-up", "lineup",
    "apresentacao", "data extra", "esgot", "formula 1", "nfl", "nba", "jogo",
]
# São Paulo (capital) e Santos
SAO_PAULO = [
    "sao paulo", " sp ", "(sp)", "sp:", " sp,", " em sp", "na capital paulista",
    "paulistano", "paulistana", "santos", "guarulhos", "congonhas",
]  + GRANDES_LOCAIS + PAVILHOES
# Resto do estado. Cidade com nome que também é palavra comum (Franca, Salto, Assis, Americana) só conta com "em" na frente.
INTERIOR = [
    "interior de sp", "interior paulista", "interior de sao paulo", "litoral paulista", "litoral de sp", "litoral norte", "baixada santista", "grande sp", "grande sao paulo", " abc ",
    "campinas", "ribeirao preto", "sao jose do rio preto", "rio preto", "sorocaba", "sao jose dos campos", "bauru", "piracicaba", "jundiai", "barretos", "jaguariuna", "presidente prudente",
    "aracatuba", "marilia", "araraquara", "sao carlos", "limeira", "taubate", "holambra", "campos do jordao", "ilhabela", "ubatuba", "caraguatatuba", "sao sebastiao", "guaruja", "praia grande",
    "sao bernardo", "santo andre", "sao caetano", "diadema", "osasco", "barueri", "alphaville", "carapicuiba", "cotia", "mogi das cruzes", "suzano", "guarulhos", "itu ", "indaiatuba", "valinhos",
    "vinhedo", "atibaia", "braganca paulista", "sao roque", "ribeirao pires", "rio claro", "botucatu", "catanduva", "votuporanga", "fernandopolis", "sertaozinho", "olimpia", "lencois paulista",
    "avare", "ourinhos", "registro (sp)", "itapetininga", "tatui", "guaratingueta", "aparecida", "lorena", "cruzeiro (sp)", "itanhaem", "bertioga", "peruibe", "mongagua", "hopi hari",
    " em franca", " em salto", " em assis", " em americana", " em jau", " em lins", " em birigui", " em jales", " em itapira", " em leme", " em araras", " em matao", " em mococa", " em paulinia",
]
# Outro lugar citado no título derruba a notícia (a não ser que também cite SP)
OUTRO_LUGAR = [
    "rio de janeiro", " rio ", "-rj", " rj", "(rj)", "belo horizonte", " bh ", " bh,", "curitiba",
    "porto alegre", "salvador", "recife", "fortaleza", "brasilia", "goiania", "florianopolis",
    "manaus", "belem", "natal (rn)", "bahia", "minas gerais", "parana", "santa catarina",
    "rio grande do sul", "pernambuco", "ceara", "cumbuco", "paris", "lisboa", "europa",
    "estados unidos", " eua", "guaxupe", "novo hamburgo", "morro de sao paulo", "pinhais", "parintins", "joinville", "balneario camboriu", "maringa", "londrina", "uberlandia",
]
# Notícias que não interessam
EXCLUIR = [
    "morre", "morte", "assassin", "assalto", "preso", "policia", "acidente", "suspeit", "mpsp", "faccao",
    "horoscopo", "receita de", " ato ", "manifestacao", "protesto", "bolsonaro",
    " lula ", "sem brasil", "super bowl", "eleicao", "candidato", "emociona",
    "arrasta", "relembre", "como foi", "como assistir", "saiba como assistir", "review",
    "o que esperar", "setlist", " da show ", " deu show ", "dicas para", "onde assistir",
    "emprego", "vagas", "concurso", "escala 6", "6x1", "6×1", "sindica", "salario",
    "premia", "premio", "premiacao", "ranking", "melhores hoteis", "open bar", "promocao",
    "desconto", "cupom", "black friday", "orcamento", "safra", "imposto", "reforma tributaria",
    "lei ", "projeto de lei", "senado", "camara", "musicas que", "motivos para",
    "veja agenda", "agenda de shows", "o que fazer", "programacao gratuita", "fim de semana em sp",
    "temporada da nba", "abertura da nba", "league pass", "prime video", "carro", "suv",
    "lancamento do", "preco e fotos", "novo template", "reune ", "reuniu", "torcida visitante", "trofeu", "rebaixamento", "relacionados", "escalacao", "jogo decisivo", "essencial para",
]
# Para um show virar alerta no celular, a manchete precisa ser de anúncio.
ANUNCIO = [
    "anuncia", "confirma", "data extra", "show extra", "nova data", "ingressos",
    "pre-venda", "venda geral", "turne", "line-up", "lineup", "atracoes", "vem ao brasil",
    "volta ao brasil", "retorno ao brasil", "primeiro show", "show unico", "adiad", "cancel",
]
# Anúncio forte: basta isto, o tipo do evento e o lugar para ir ao celular
ANUNCIO_FORTE = [
    "anuncia", "confirma", "vem ao brasil", "volta ao brasil", "retorna ao brasil", "retorno ao brasil", "desembarca", "fara show", "fara unico show", "tera show", "data extra", "show extra",
    "nova data", "novas datas", "pre-venda", "venda geral", "abre venda", "abrem venda", "ingressos a venda", "ja estao a venda", "comecam a ser vendidos", "estreia brasileira", "primeiro show no brasil",
    "line-up", "lineup", "tera tres dias", "tera dois dias", "acontece em", "sera em", "data, local e ingressos", "quando comprar", "como comprar", "veja datas", "veja data", "show unico", "unico show",
]
# Guia e programação de evento que já começou a ser divulgado: fica no registro
GUIA = ["painel", "paineis", "guia", "ativacao", "programacao", "atracoes", "transfer", "como chegar", "o que levar", "horarios", "mapa do"]
# No interior e no litoral só vai ao celular o que junta gente de fora da cidade
GRANDE_INTERIOR = ["rodeio", "rodeo", "festa do peao", "festival", "agrishow", "expoflora", "expo ", "carnaval", "reveillon", "estadio", "arena", "turne", "joao rock", "congresso", "feira", "hopi hari", "internacional"]
# Palavras que aparecem em toda manchete de evento: não servem para dizer se duas notícias falam da mesma coisa
GENERICAS = set("""show shows anuncia anunciam anunciado anunciada anunciou anunciados confirma confirmam confirmado confirmada confirmados sao paulo paulista brasil brasileiro brasileira ingresso ingressos venda vendas
turne tour data datas extra veja para como com dos das nos nas sera serao unico unica primeira primeiro retorna volta festival pre geral inicio precos preco local saiba comprar 2026 2027 2028 apresentacao apresentacoes capital
abre abrem esgotados esgotam esgota esgotado tem mais sobre pelo pela apos anos ano dia dias janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro onde quando quem faz fara fazem traz chega
vai mundial nova novo novas novos neste nesta semana domingo sabado sexta segunda terca quarta quinta feira evento eventos programacao atracoes atracao line confira pais banda cantor cantora grupo edicao headliner principal
internacional retorno retornam voltam comecam comeca valores detalhes tudo sabe que uma um por ser sao entre ate desde estreia noite publico cidade estado interior exclusivo exclusiva exclusivos""".split())
# Para um evento já acompanhado virar alerta: novidade de data, venda ou programação
NOVIDADE = [
    "data", "datas", "ingresso", "pre-venda", "venda", "adiad", "cancel", "line-up", "lineup",
    "programacao", "atracoes", "extra", "anuncia", "confirma data", "confirma edicao",
    "2028", "nova edicao", "visitantes", "expositores",
]

# Ruptura: um fato que trava a cidade (fato) atingindo transporte, energia ou via principal (alvo).
# Fica só como registro (sem aviso no celular); o Radar mostra na aba Clima.
RUPTURA_FATO = [
    "greve", "paralisa", "paralisad", "enchente", "alaga", "temporal", "chuva", "apagao", "sem energia",
    "falta de energia", "falta de luz", "sem luz", "queda de energia", "queda de arvore", "manifestacao",
    "protesto", "interdit", "bloquei", "fechad", "intransit", "cancela", "falha", "velocidade reduzida", " pane ",
]
RUPTURA_ALVO = [
    "metro", "cptm", "viaquatro", "viamobilidade", "onibus", "sptrans", "rodoviaria", "aeroporto", "voos",
    "guarulhos", "congonhas", "avenida paulista", "marginal", "rodoanel", "energia", "enel", "sabesp",
    "trens", "trem ", "linhas ", "linha 1", "linha 2", "linha 3", "linha 4", "linha 5", "linha 7", "linha 8", "linha 9", "estacao", "tunel", "transito", " vias", "luz ",
]
# Alvos que só existem em São Paulo: dispensam "São Paulo" na manchete
RUPTURA_ALVO_SP = ["avenida paulista", "cptm", "viaquatro", "viamobilidade", "sptrans", "metroviari", "enel", "sabesp", "marginal pinheiros", "marginal tiete"]
RUPTURA_RUIDO = [
    "horoscopo", "bolsonaro", " lula ", "eleicao", "candidato", "vagas", "concurso", "emprego", "filme",
    "serie ", "review", "campeonato", "jogo", "morre", "assalto", "novela", "ensaio",
    "concessao", "direito a", "advogado", "indeniz", "explica como", "londres", "paris", "nova york",
]
