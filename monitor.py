"""Radar de Eventos · monitor 24h

Busca notícias de eventos em São Paulo no Google Notícias, classifica por
prioridade e manda os novos para o WhatsApp pelo CallMeBot. Guarda o que já
viu em estado/vistos.json e registra todos os alertas em estado/alertas.json
(esse arquivo é lido pelo Claude para atualizar o Radar no claude.ai).

Variáveis de ambiente (segredos do GitHub). Configure pelo menos um canal:
  CALLMEBOT_PHONE   seu número com DDI e DDD, só dígitos (ex.: 5511999999999)
  CALLMEBOT_APIKEY  a chave que o CallMeBot mandou no seu WhatsApp
  TELEGRAM_TOKEN    token do bot criado no @BotFather
  TELEGRAM_CHAT_ID  seu id de chat no Telegram
  NTFY_TOPIC        nome do tópico no app ntfy (notificação no celular, grátis)
  GREENAPI_URL      apiUrl da instância Green-API (ex.: https://7103.api.greenapi.com)
  GREENAPI_INSTANCE idInstance da Green-API
  GREENAPI_TOKEN    apiTokenInstance da Green-API
  WHATSAPP_TO       número que recebe os alertas, só dígitos com 55 e DDD
  GREENAPI_GRUPO_APE id do grupo "Operação Precificação" (opcional, termina em @g.us)
Opcionais:
  MODO_TESTE=1      não envia nada, só imprime
  GRUPO=a|b|c|d|e   força um grupo de buscas (padrão: reveza pelo minuto)
"""
import base64
import hashlib
import html as html_mod
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

from buscas import (ARTISTAS, VENDA, BUSCAS, COMERCIAL, CRITICO, EVENTO, EXCLUIR, PAVILHOES, EVENTOS_SP, DEMANDA, OUTRO_LUGAR, NOVIDADE,
                    GRANDES_LOCAIS, HOTELARIA, SAO_PAULO, INTERIOR, GRANDE_INTERIOR, GUIA, ANUNCIO, ANUNCIO_FORTE, GENERICAS, RUPTURA_FATO, RUPTURA_ALVO, RUPTURA_ALVO_SP, RUPTURA_RUIDO)

import imagem
import tags as tags_mod

AQUI = os.path.dirname(os.path.abspath(__file__))
ESTADO = os.path.join(AQUI, "estado")
VISTOS = os.path.join(ESTADO, "vistos.json")
ALERTAS = os.path.join(ESTADO, "alertas.json")
AGENDA_NOVOS = os.path.join(ESTADO, "agenda_novos.json")
CIDADE = os.path.join(ESTADO, "cidade.json")
MAX_POR_TAG = 15          # notícias por rodada que só chegam porque a tag está em "tudo": o resto fica no Faro
MAX_BUSCAS_TAG = 12       # buscas por rodada das tags que o time criou
SP_TZ = timezone(timedelta(hours=-3))
JANELA_H = 48           # só notícias publicadas nas últimas 48 horas
MAX_VISTOS = 5000
MAX_ALERTAS = 1500
MAX_POR_MENSAGEM = 8
MAX_LINKS_REAIS = 15      # consultas ao Bing por execução, para achar o link real e a imagem
# WhatsApp só para o que é grande (pedido de Pedro em 10/12/2026: "tá chegando de tudo... os eventos mais importantes").
# O resto continua com a mesma prioridade no arquivo e no Faro (vira card, aparece no painel); só não toca o celular.
AVISA_CELULAR = {"CRITICO", "FONTE", "ALTO", "COMERCIAL+", "COMERCIAL", "TAG"}  # EVENTO (notícia comum de show, painel da CCXP etc.) fica só no Faro
PUBLICO_AVISO = 10000     # evento novo da agenda avisa a partir deste público...
LOCAIS_AVISO = ["allianz", "morumbi", "pacaembu", "neo quimica", "interlagos", "nubank parque", "sambodromo"]  # ...ou em estádio/arena grande
MAX_AGENDA_AVISO = 5      # por rodada: fonte nova na agenda não vira enxurrada (09/12/2026: 155 avisos de uma vez)
UA = "Mozilla/5.0 (RadarEventosApe/1.0; +https://github.com)"
TESTE = os.environ.get("MODO_TESTE") == "1"


def norm(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return " " + re.sub(r"\s+", " ", t.lower()) + " "


def chave(titulo):
    t = re.sub(r"\s+-\s+[^-]+$", "", titulo or "")  # tira " - Nome da fonte"
    t = norm(t)
    t = re.sub(r"[^a-z0-9 ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()[:140]


def carregar(caminho, padrao):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return padrao


def salvar(caminho, dados):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)


# O Google Notícias devolve 429 (muitas buscas) em até 1 de cada 5 buscas por rodada (medido em 16/12/2026): espera e tenta
# de novo, e a rodada passa a ir mais devagar até o fim, em vez de perder a busca.
PAUSA = {"s": 1.2, "inicio": time.time()}
TETO_REPETIR = 240  # segundos: depois disso não espera mais (o workflow corta em 8 min; a rodada leva até ~3 min)


def buscar(consulta, tentativas=3, espera=10):
    q = urllib.parse.quote(f"{consulta} when:2d")
    url = f"https://news.google.com/rss/search?q={q}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for t in range(tentativas):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raiz = ET.fromstring(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or t == tentativas - 1 or time.time() - PAUSA["inicio"] > TETO_REPETIR:
                raise
            PAUSA["s"] = min(PAUSA["s"] * 2, 2.5)
            time.sleep(espera * (t + 1))
    itens = []
    for it in raiz.iter("item"):
        titulo = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        fonte = (it.findtext("source") or "").strip()
        # site que publicou (atributo url do <source>): o painel usa para mostrar o logo do jornal
        src = it.find("source")
        fonte_url = (src.get("url") or "").strip() if src is not None else ""
        desc = re.sub(r"<[^>]+>", " ", it.findtext("description") or "")
        try:
            pub = parsedate_to_datetime(it.findtext("pubDate"))
        except (TypeError, ValueError):
            pub = None
        itens.append({"titulo": titulo, "link": link, "fonte": fonte, "fonteUrl": fonte_url, "pub": pub, "busca": consulta, "desc": desc})
    return itens


def anuncio_de_evento(titulo):
    """True quando a manchete anuncia um evento (show, festival, feira, jogo...) com palavra de anúncio.

    Não muda a prioridade nem o envio ao celular: só marca o alerta para o Radar criar o card no Kanban,
    mesmo quando a manchete fica como simples registro. Cancelamento e adiamento ficam de fora (mudança de data).
    """
    t = " " + norm(titulo) + " "
    # Listas de "onde ir" e guias não anunciam evento nenhum
    return tem(t, EVENTO) and tem(t, ANUNCIO) and not tem(t, ["cancel", "adiad", "onde tem", "melhores", "guia", "o que fazer", "atracoes para", "roteiro"])


def escolher_link_real(titulo, xml):
    """Acha, no RSS de notícias do Bing, a mesma matéria do título e devolve o link real do jornal e a miniatura.

    O link do Google Notícias é um redirecionador sem imagem. Só vale se o título bater (>= 60% das palavras).
    shortcut: depende do formato do RSS do Bing e acerta cerca de metade; quando falha o painel segue com o logo do jornal.
    """
    alvo = palavras(titulo)
    melhor = None
    for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
        t = re.search(r"<title>(.*?)</title>", it, re.S)
        l = re.search(r"<link>(.*?)</link>", it, re.S)
        if not t or not l:
            continue
        outro = palavras(html_mod.unescape(t.group(1)))
        nota = len(alvo & outro) / max(1, len(alvo | outro))
        if nota >= 0.6 and (not melhor or nota > melhor[0]):
            melhor = (nota, it, html_mod.unescape(l.group(1)))
    if not melhor:
        return {}
    link = melhor[2]
    if "apiclick" in link:  # o endereço do jornal vem no parâmetro url
        link = (urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get("url") or [""])[0]
    if not re.match(r"https?://", link):
        return {}
    out = {"linkReal": link}
    img = re.search(r"<News:Image>(.*?)</News:Image>", melhor[1], re.S)
    if img and re.match(r"https://", html_mod.unescape(img.group(1)).strip()):
        out["imagem"] = html_mod.unescape(img.group(1)).strip()
    return out


def resolver_link(titulo):
    try:
        url = "https://www.bing.com/news/search?" + urllib.parse.urlencode({"q": titulo, "format": "rss", "mkt": "pt-BR"})
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return escolher_link_real(titulo, r.read(600_000).decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        print(f"Link real indisponível: {e}")
        return {}


def link_no_site(titulo, site):
    """Plano B do link real: a busca aberta (WordPress) do próprio jornal, quando o robots.txt dele deixa. {} se não achar."""
    site = (site or "").rstrip("/")
    if not re.match(r"https?://[^/]+$", site) or re.search(r"instagram|facebook|youtube|tiktok|//t\.co$|//x\.com$|eventim", site) or time.time() - PAUSA["inicio"] > TETO_REPETIR:
        return {}
    url = f"{site}/wp-json/wp/v2/posts?" + urllib.parse.urlencode({"search": titulo, "per_page": 5, "_fields": "link,title"})
    abre = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=6)  # noqa: E731
    try:
        robots = urllib.robotparser.RobotFileParser()
        try:
            with abre(site + "/robots.txt") as r:
                robots.parse(r.read(200_000).decode("utf-8", "replace").splitlines())
        except urllib.error.HTTPError as e:
            if e.code != 404:  # sem robots.txt pode; recusado, não
                return {}
            robots.parse([])
        if not robots.can_fetch(UA, url):
            return {}
        with abre(url) as r:
            return escolher_no_site(titulo, site, json.loads(r.read(600_000)))
    except Exception:  # noqa: BLE001  (site sem essa busca é o normal)
        return {}


def escolher_no_site(titulo, site, posts):
    """Dos resultados do jornal, o de título mais parecido (>= 60% das palavras) e no mesmo site."""
    dono = lambda u: re.sub(r"^www\.", "", urllib.parse.urlparse(u).hostname or "")  # noqa: E731
    alvo, melhor = palavras(titulo), (0, "")
    for p in posts:
        outro, link = palavras(html_mod.unescape(re.sub(r"<[^>]+>", "", p["title"]["rendered"]))), p["link"]
        nota = len(alvo & outro) / max(1, len(alvo | outro))
        if nota >= 0.6 and nota > melhor[0] and re.match(r"https?://", link) and dono(link) == dono(site):
            melhor = (nota, link)
    return {"linkReal": melhor[1]} if melhor[1] else {}


def palavras(titulo):
    return {w for w in chave(titulo).split() if len(w) > 3}


def parecido(a, b, minimo=0.6):
    if not a or not b:
        return False
    return len(a & b) / len(a | b) >= minimo


def assunto(titulo):
    """O que a manchete tem de próprio (artista, festival, casa) e em que pé está: anúncio, data extra, esgotou ou cancelou."""
    t = norm(titulo)
    fase = "cancelou" if tem(t, ["cancel", "adiad", "adia "]) else "extra" if tem(t, ["data extra", "show extra", "nova data", "novas datas", "segunda data"]) else "esgotou" if "esgot" in t else ""
    ws = chave(titulo).split()
    propria = lambda w: len(w) > 2 and w not in GENERICAS  # noqa: E731
    pares = {(p, q) for p, q in zip(ws, ws[1:]) if propria(p) and propria(q) and not (p in DE_EVENTO or q in DE_EVENTO)}
    proprias = {w for w in ws if propria(w)}
    return (proprias - DE_EVENTO) or proprias, fase, palavras(titulo), pares  # "The Town anuncia X": o assunto é o X


def mesma_noticia(a, b):
    """Duas manchetes do mesmo fato. Compara só as palavras próprias: antes, "Placebo anuncia show em São Paulo" apagava "Pixies anuncia show em São Paulo"."""
    (x, fx, px), (y, fy, py) = a[:3], b[:3]
    if fx != fy:
        return False
    if not x or not y:
        return parecido(px, py)
    if a[3] & b[3]:  # mesmo nome próprio de duas palavras ("andrea bocelli"), fora nome de festival, que se repete a cada atração
        return True
    c, menor, maior = len(x & y), min(len(x), len(y)), max(len(x), len(y))
    return c / menor >= 0.6 and (menor > 1 or maior <= 4)


DE_EVENTO = {w for e in EVENTOS_SP for w in e.split()}


def tem(texto, lista):
    return any(p in texto for p in lista)


# Crítico só quando a manchete ANUNCIA o show grande gratuito na Paulista (ou em Interlagos). Antes bastava a palavra "megashow":
# em 11 a 15/12/2026 saíram como crítico uma pesquisa Datafolha, um gasto da prefeitura, o Natal de Campinas e um show do Thiaguinho.
ANUNCIO_CRITICO = ANUNCIO_FORTE + ["tera ", "vai ter", "fara ", "recebe ", "confirmad", "anunciad"]
NAO_CRITICO = ["pesquisa", "datafolha", "aprova", "gastar", "gasto", "custo", "estudo", "levantamento", "balanco", "prepara", "natal", "relembr", "aniversario de"]


# "Lençóis Paulista terá show gratuito" saiu como crítico em 21/12/2026: "Paulista" de cidade, bairro ou região não é a avenida.
OUTRA_PAULISTA = re.compile(r"\b(braganca|cabralia|cachoeira|campo limpo|campos novos|cristais|euclides da cunha|florida|inubia|itaim|itapirapua|jardim|laranjal|lencois|maraba|monte azul|nazare|neves|nova canaa"
                            r"|palmares|paraguacu|patrocinio|pedrinhas|tupi|uniao|vargem grande|varzea|interior|litoral|oeste|campeonato) paulista\b")


def critico_de_verdade(t):
    t = OUTRA_PAULISTA.sub(" ", t)
    return tem(t, ["paulista", "interlagos"]) and tem(t, ANUNCIO_CRITICO) and not tem(t, NAO_CRITICO)


def classificar(item):
    """Decide se a notícia vai para o celular e com qual prioridade.

    Só vai para o celular o que mexe na demanda em São Paulo/Santos:
    megashow, show ou festival anunciado em casa grande, feira ou congresso em
    pavilhão, eventos que o Radar já acompanha e notícias de ocupação hoteleira
    na cidade. O resto vira REGISTRO (fica no arquivo para o Claude) ou é descartado.
    """
    t = (" " + norm(item["titulo"]) + " ").replace("grande premio", "gp")
    em_interior = tem(t, INTERIOR)
    em_sp = tem(t.replace("morro de sao paulo", " "), SAO_PAULO)
    fora = tem(t, OUTRO_LUGAR) and not em_sp and not em_interior
    # Ruptura vem antes de EXCLUIR (que descarta "greve", "protesto" etc.). Notícia de show/evento segue o caminho
    # de sempre (cancelamento e data extra continuam indo ao celular) e o megashow mantém a prioridade máxima.
    if (not fora and not tem(t, CRITICO) and not tem(t, EVENTO) and not tem(t, RUPTURA_RUIDO) and tem(t, RUPTURA_FATO) and tem(t, RUPTURA_ALVO)
            and (em_sp or tem(t, RUPTURA_ALVO_SP))):
        return ("REGISTRO", "⚠️ Ruptura em SP", "ruptura")
    if tem(t, EXCLUIR):
        return None
    if fora:
        return None
    if ((tem(t, CRITICO) or ("paulista" in t and ("show" in t or "mega" in t) and ("gratuit" in t or "prefeitura" in t or "nunes" in t)))
            and critico_de_verdade(t)):
        return ("CRITICO", "🚨 MEGASHOW / PAULISTA")
    conhecido = tem(t, EVENTOS_SP)
    if tem(t, HOTELARIA) and tem(t, DEMANDA) and em_sp:
        return ("COMERCIAL+", "🏨 Hotelaria em SP: ocupação e demanda")
    if tem(t, ["movimentar", "impacto economico"]) and em_sp:
        return ("COMERCIAL+", "🏨 Hotelaria em SP: ocupação e demanda")
    if tem(t, EVENTO) and tem(t, ANUNCIO) and (tem(t, GRANDES_LOCAIS) or conhecido):
        return ("ALTO", "🎤 Grande evento anunciado")
    if tem(t, COMERCIAL) and (tem(t, PAVILHOES) or (conhecido and tem(t, NOVIDADE))):
        return ("COMERCIAL", "💼 Feira / congresso em SP")
    if conhecido and tem(t, NOVIDADE) and not tem(t, GUIA):
        return ("EVENTO", "🎫 Evento acompanhado pelo Radar")
    if em_sp and tem(t, EVENTO) and tem(t, ["pre-venda", "venda geral", "data extra", "show extra", "nova data", "adiad", "cancel"]):
        _mudanca = tem(t, ["data extra", "show extra", "nova data", "adiad", "cancel"])
        return ("EVENTO", "🎫 Venda, data extra ou mudança de data em SP", "mudanca-data" if _mudanca else None)
    if em_sp and tem(t, EVENTO) and (tem(t, ANUNCIO_FORTE) or (tem(t, ANUNCIO) and tem(t, [" no brasil", " ao brasil", "pela primeira vez"]))):
        return ("EVENTO", "🎤 Evento anunciado em SP")
    if em_interior and not em_sp and tem(t, EVENTO + COMERCIAL + ["rodeio", "festa do peao"]) and tem(t, ANUNCIO_FORTE) and tem(t, GRANDE_INTERIOR):
        return ("EVENTO", "📍 Evento no interior e litoral")
    # "X anuncia show no Brasil" sem dizer a cidade: quase sempre passa por São Paulo
    if tem(t, ["show", "turne", "festival"]) and tem(t, ANUNCIO_FORTE) and tem(t, [" no brasil", " ao brasil", " pelo brasil", "em solo brasileiro"]):
        return ("EVENTO", "🌎 Show no Brasil (confira a cidade)")
    if (em_sp or em_interior) and (tem(t, EVENTO) or tem(t, COMERCIAL)):
        return ("REGISTRO", "Registro (sem aviso)")
    return None


def consulta_artista(nome):
    return f'"{nome}" (ingressos OR esgotado OR esgotados OR esgotam OR "data extra" OR "pré-venda" OR turnê)'


def fala_da_venda(titulo, artista):
    """True quando a manchete cita o artista (nome inteiro) e fala de ingresso, data extra ou turnê."""
    def limpo(x):
        return " " + re.sub(r"[^a-z0-9]+", " ", norm(x).replace("&", " e ")).strip() + " "
    # sem o nome do jornal no fim, para "Ingresso.com" ou "Turnê News" não contarem como assunto
    t = re.sub(r"\s+-\s+[^-]+$", "", titulo or "")
    return limpo(artista) in limpo(t) and tem(norm(t), VENDA)


ORDEM = ["CRITICO", "FONTE", "ALTO", "COMERCIAL+", "COMERCIAL", "EVENTO", "TAG", "REGISTRO"]


def aplicar_tags(novos, t):
    """As tags ligadas no Faro decidem o que vai para o WhatsApp. Só marca: quem não passa continua no arquivo e no painel.

    "importante" é a prioridade de sempre (qualquer uma menos REGISTRO). Tag em "tudo" leva também o registro, com a prioridade TAG.
    """
    if not t:
        return novos
    por_tag = 0
    for x in novos:
        x["tags"] = t.de(x["titulo"])
        importante = x["prioridade"] != "REGISTRO"
        quem = t.passa(x["tags"], importante)
        if importante and not quem:
            x["silenciada"] = True
        elif quem and not importante and por_tag < MAX_POR_TAG:
            por_tag += 1
            x.update(prioridade="TAG", rotulo=f"🏷️ {t.por_id[quem]['nome']}")
    return novos


# Apuração antes do WhatsApp (pedido de Pedro em 16/12/2026: "antes de enviar no zap tem que ter a apuração, não devemos enviar notícias
# repetidas"). O monitor comparava manchetes; agora compara o EVENTO e a fase dele. "The Town abre venda", "VIP esgota", "Card esgota"
# eram 14 avisos num dia; agora é um aviso por fase. Quem não passa continua no arquivo e no Faro, marcado "repetida".
FASES = [("cancelou", ["cancel", "adiad", "adia ", "suspens"]),
         ("extra", ["data extra", "datas extras", "show extra", "shows extras", "nova data", "novas datas", "mais datas", "segunda data"]),
         ("esgotou", ["esgot"]),
         ("venda", ["venda", "ingresso", "pre-venda", "comprar"])]
DIAS_FASE = {"anuncio": 180, "venda": 30, "esgotou": 30, "extra": 3, "cancelou": 7}  # depois disso a mesma fase pode avisar de novo
DIAS_SEM_REPETIR = 14  # manchete sem evento conhecido: não repete o mesmo fato avisado nestes dias
EVENTOS_CHAVE = [e for e in EVENTOS_SP if e != "megashow"] + [norm(a) for a in ARTISTAS]


NAO_ATRACAO = {"brasil", "sao", "paulo", "sideshow", "sideshows", "palco", "veja", "grammy"}


def atracoes(titulo):
    """Nomes de atração na manchete, em ordem: palavra com maiúscula que o assunto() já considera própria (fora nome de evento).
    A primeira palavra só conta se for toda maiúscula ou seguida de outro nome ("BUDAH é", "Bon Jovi"), senão é início de frase ("Faltam 100")."""
    proprias, ws = assunto(titulo)[0], re.findall(r"[^\W\d_][\w-]*", titulo)
    nomes = []
    for i, w in enumerate(ws):
        n = norm(w).strip()
        if not w[0].isupper() or n not in proprias or n in NAO_ATRACAO or n in nomes:
            continue
        if i == 0 and not (w.isupper() or (len(ws) > 1 and ws[1][0].isupper())):
            continue
        nomes.append(n)
    return nomes


NOMES_URL = tags_mod.URL.replace("/publico/tags", "/publico/nomes-eventos")
SO_EVENTO = {"carnaval", "reveillon", "natal", "festival", "feira", "congresso", "show", "shows", "expo", "virada", "parada", "marcha", "turne", "tour", "festa"}
EVENTOS_FARO = []  # chaves dos cards do Faro; main() preenche a cada rodada
CARDS_FARO = {}  # chave -> card (id, início, fim, local, porte), para a mensagem dizer o que fazer; nunca gravado no repo
FARO = "https://farodemanda.com.br"


def chave_evento(nome):
    """Card do Faro vira chave curta que aparece em manchete: "Slayer · Reign in Blood 40 anos" -> "slayer". Nome que é manchete inteira não serve."""
    parte = re.split(r"\s[·:;|–—-]\s|[(:;|·*]", nome)[0]
    ws = [w for w in norm(parte).split() if not re.fullmatch(r"\d+[ao]?", w)]
    c = " ".join(ws)
    if not ws or len(ws) > 4 or (len(ws) == 1 and (len(c) < 6 or c in SO_EVENTO or c in GENERICAS)):
        return None
    return c


def carregar_nomes():
    """Nomes dos cards futuros do Faro. Sem resposta, a apuração segue só com as listas do buscas.py."""
    try:
        req = urllib.request.Request(NOMES_URL, headers={"User-Agent": "RadarEventos/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            dados = json.loads(r.read().decode("utf-8"))
        nomes = dados["nomes"]
        CARDS_FARO.clear()
        for card in sorted(dados.get("eventos", []), key=lambda e: e.get("inicio") or "9999"):  # o mais próximo fica com a chave
            CARDS_FARO.setdefault(chave_evento(card.get("nome") or ""), card)
        CARDS_FARO.pop(None, None)
        EVENTOS_FARO[:] = sorted({c for c in map(chave_evento, nomes) if c and c not in EVENTOS_CHAVE}, key=len, reverse=True)
        print(f"Apuração: {len(EVENTOS_FARO)} eventos do Faro.")
    except Exception as e:  # noqa: BLE001
        print(f"Apuração: o Faro não respondeu ({e}); seguindo só com as listas fixas.")


COLA_OK = {"mc", "dj", "banda", "show", "shows", "tour", "turne", "brasil", "sp"}  # vizinho com maiúscula que não muda de quem se fala ("Mc Livinho")


def solta(titulo, e):
    """Card de uma palavra só ("jungle", "simone", "europe") vale se a palavra não estiver colada a outro nome:
    "Jungle Fight", "Simone Mendes" e "Europa League" são outra coisa. Na dúvida não casa e a manchete cai na comparação comum."""
    ws = titulo.split()
    for i, w in enumerate(ws):
        if norm(w).strip().strip(".,:;!?\"'“”‘’()") != e:
            continue
        viz = ([ws[i - 1]] if i and not re.search(r"[.,:;!?·|–—-]$", ws[i - 1]) else []) + ([ws[i + 1]] if i + 1 < len(ws) and not re.search(r"[,:;!?·|]$", w) else [])
        if not any(v[0].isupper() and len(norm(v).strip()) > 2 and norm(v).strip() not in COLA_OK for v in viz):
            return True
    return False


def evento_e_fase(titulo):
    t = " " + norm(titulo) + " "
    ev = next((e for e in EVENTOS_CHAVE + EVENTOS_FARO if f" {e} " in t and (" " in e or e in EVENTOS_CHAVE or solta(titulo, e))), None)
    return ev, next((f for f, ps in FASES if tem(t, ps)), "anuncio")


def repetida(x, avisados, ja, agora):
    """True se já foi avisado; senão anota evento, fase e atrações como avisados e devolve False."""
    ev, fase = evento_e_fase(x["titulo"])
    nomes = atracoes(x["titulo"]) if ev and fase == "anuncio" else []
    if nomes:  # atração nova de evento já avisado também avisa; a atração principal repetida, não (Pedro, 16/12/2026)
        ja_ev = avisados.setdefault(ev, {})
        if "a:" + nomes[0] in ja_ev:
            return True
        for n in nomes:
            ja_ev["a:" + n] = agora.isoformat()
        ja_ev.setdefault("anuncio", agora.isoformat())
    elif ev:
        quando = avisados.get(ev, {}).get(fase)
        if quando and (agora - datetime.fromisoformat(quando)).days < DIAS_FASE[fase]:
            return True
        avisados.setdefault(ev, {})[fase] = agora.isoformat()
    a = assunto(x["titulo"])
    if any(mesma_noticia(a, j) for j in ja):
        return True
    ja.append(a)
    return False


def quando_de(a):
    t = datetime.fromisoformat(a.get("detectadoEm") or "2000-01-01")
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def apurar(novos, vistos, alertas, agora=None):
    """Marca "repetida" o que já foi avisado: mesmo evento na mesma fase, mesma atração, ou o mesmo fato (sem evento conhecido) nos últimos dias."""
    agora = agora or datetime.now(timezone.utc)
    avisados = vistos.setdefault("avisados", {})
    enviados = [a for a in alertas if (a.get("enviado") or a.get("naFila")) and a.get("prioridade") in AVISA_CELULAR]  # na fila do resumo conta como avisado
    if not vistos.get("avisadosSemeado"):  # a memória nasceu vazia em 16/12/2026: uma vez, aprende com o que já foi mandado (fica com a data real de cada aviso)
        for a in sorted(enviados, key=lambda a: a.get("detectadoEm", "")):
            repetida(a, avisados, [], quando_de(a))
        vistos["avisadosSemeado"] = True
    corte = (agora - timedelta(days=DIAS_SEM_REPETIR)).isoformat()
    ja = [assunto(a["titulo"]) for a in enviados if a.get("detectadoEm", "") >= corte]
    for x in sorted(novos, key=lambda x: ORDEM.index(x["prioridade"])):  # o mais quente reclama o evento primeiro
        if x["prioridade"] in AVISA_CELULAR and not x.get("silenciada") and repetida(x, avisados, ja, agora):
            x["repetida"] = True
    velho = (agora - timedelta(days=200)).isoformat()
    vistos["avisados"] = {e: f for e, f in ((e, {k: v for k, v in fs.items() if v >= velho}) for e, fs in avisados.items()) if f}
    return novos


def da_cidade(vistos, recentes, conhecidas, t):
    """Notícias da coleta da cidade (cidade.py) que o time quer por tag. Ela não manda mensagem: quem manda é o monitor."""
    c = carregar(CIDADE, {"itens": []})
    ate = vistos.get("cidadeAte")
    vistos["cidadeAte"] = max([x["d"] for x in c["itens"] if x.get("d")] + [ate or ""])
    if not t or ate is None:
        return []  # primeira vez: começa a contar daqui, sem mandar o que já estava guardado
    out = []
    for x in c["itens"]:
        k = chave(x["t"])
        if x.get("d", "") <= ate or k in conhecidas or not t.passa(t.de(x["t"]), False):
            continue
        a = assunto(x["t"])
        if any(mesma_noticia(a, r) for r in recentes):
            continue
        conhecidas.add(k)
        vistos["chaves"].append(k)
        recentes.append(a)
        out.append({"id": k[:80], "titulo": x["t"], "fonte": x["f"], "fonteUrl": "", "link": x["u"], "publicado": x["p"] + "+00:00", "prioridade": "REGISTRO", "rotulo": "Registro (sem aviso)",
                    "busca": "notícias da cidade", "detectadoEm": datetime.now(timezone.utc).isoformat()})
    return out


def _get(url, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.read().decode("utf-8", "ignore")


def _whatsapp(texto):
    phone = os.environ.get("CALLMEBOT_PHONE", "").strip()
    key = os.environ.get("CALLMEBOT_APIKEY", "").strip()
    if not phone or not key:
        return None
    url = ("https://api.callmebot.com/whatsapp.php?phone=" + urllib.parse.quote(phone)
           + "&text=" + urllib.parse.quote(texto) + "&apikey=" + urllib.parse.quote(key))
    st, corpo = _get(url)
    return st == 200 and "error" not in corpo.lower()[:300]


LEGENDA_MAX = 1024  # limite da legenda de foto na Green-API


def tamanho(t):
    return len(t.encode("utf-16-le")) // 2  # emoji conta dois, como no WhatsApp


def legenda(texto):
    """O texto que cabe embaixo da foto. Passou do limite: tira itens inteiros do fim e diz quantos ficaram no Faro. None se nem o primeiro couber."""
    if tamanho(texto) <= LEGENDA_MAX:
        return texto
    cab, *itens = re.split(r"\n(?=• )", texto)
    for n in range(len(itens) - 1, 0, -1):
        linhas = "\n".join([cab] + itens[:n]).rstrip().split("\n")
        while linhas and (not linhas[-1].strip() or re.match(rf"({'|'.join(ICONE_PRI.values())}) \*", linhas[-1])):
            linhas.pop()  # título de grupo que ficou sem item
        t = "\n".join(linhas) + f"\n\ne mais {len(itens) - n} no Faro: {FARO}"
        if tamanho(t) <= LEGENDA_MAX:
            return t
    return None


def _greenapi_foto(chat_id, texto, png):
    """Foto com a mensagem na legenda. False quando não deu: quem chama manda só o texto."""
    leg = legenda(texto)
    if not leg:
        return False
    lim = "faro" + os.urandom(12).hex()
    campo = lambda nome, v: f'--{lim}\r\nContent-Disposition: form-data; name="{nome}"\r\n\r\n{v}\r\n'.encode("utf-8")  # noqa: E731
    corpo = (campo("chatId", chat_id) + campo("fileName", "faro.png") + campo("caption", leg)
             + f'--{lim}\r\nContent-Disposition: form-data; name="file"; filename="faro.png"\r\nContent-Type: image/png\r\n\r\n'.encode() + png + f"\r\n--{lim}--\r\n".encode())
    base = os.environ["GREENAPI_URL"].strip().rstrip("/")  # o mesmo do texto: o endereço "media" da documentação não responde nesta conta (26/12/2026)
    req = urllib.request.Request(f"{base}/waInstance{os.environ['GREENAPI_INSTANCE'].strip()}/sendFileByUpload/{os.environ['GREENAPI_TOKEN'].strip()}", data=corpo,
                                 headers={"User-Agent": UA, "Content-Type": f"multipart/form-data; boundary={lim}"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status == 200 and "idMessage" in r.read().decode("utf-8", "ignore")
    except Exception as erro:  # noqa: BLE001
        print(f"Foto não aceita ({getattr(erro, 'code', type(erro).__name__)}): vai só o texto.")
        return False


def _greenapi_enviar(chat_id, texto):
    base = os.environ.get("GREENAPI_URL", "").strip().rstrip("/")
    inst = os.environ.get("GREENAPI_INSTANCE", "").strip()
    tok = os.environ.get("GREENAPI_TOKEN", "").strip()
    if not base or not inst or not tok or not chat_id:
        return None
    # IMAGEM_WHATSAPP (variável do GitHub): vazio = só texto; "eu" = foto só para o número de Pedro; "todos" = também no grupo
    if getattr(texto, "quadro", None) and os.environ.get("IMAGEM_WHATSAPP", "").strip() in (("todos",) if chat_id.endswith("@g.us") else ("eu", "todos")):
        png = texto.png()
        if png and _greenapi_foto(chat_id, texto, png):
            return True
    corpo = json.dumps({"chatId": chat_id, "message": texto, "linkPreview": False}).encode("utf-8")
    req = urllib.request.Request(f"{base}/waInstance{inst}/sendMessage/{tok}", data=corpo,
                                 headers={"User-Agent": UA, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status == 200 and "idMessage" in r.read().decode("utf-8", "ignore")


def _greenapi(texto):
    para = re.sub(r"\D", "", os.environ.get("WHATSAPP_TO", ""))
    if not para:
        return None
    return _greenapi_enviar(para + "@c.us", texto)


def _greenapi_grupo(texto):
    grupo = os.environ.get("GREENAPI_GRUPO_APE", "").strip()
    if not grupo:
        return None
    if not grupo.endswith("@g.us"):
        grupo += "@g.us"
    return _greenapi_enviar(grupo, texto)


def _telegram(texto):
    token = os.environ.get("TELEGRAM_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat:
        return None
    dados = urllib.parse.urlencode({"chat_id": chat, "text": texto.replace("*", ""),
                                    "disable_web_page_preview": "true"}).encode()
    st, corpo = _get(f"https://api.telegram.org/bot{token}/sendMessage", dados)
    return st == 200 and '"ok":true' in corpo


def _ntfy(texto):
    topico = os.environ.get("NTFY_TOPIC", "").strip()
    if not topico:
        return None
    critico = "ALERTA CRÍTICO" in texto
    titulo = "Faro · ALERTA CRÍTICO" if critico else "Faro · Hárpia"
    req = urllib.request.Request(
        "https://ntfy.sh/" + urllib.parse.quote(topico), data=texto.replace("*", "").encode("utf-8"),
        headers={"User-Agent": UA, "Title": titulo.encode("utf-8").decode("latin-1", "ignore"),
                 "Priority": "urgent" if critico else "default", "Tags": "rotating_light" if critico else "calendar"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status == 200


def enviar(texto):
    """Envia por todos os canais configurados (WhatsApp e/ou Telegram)."""
    if TESTE:
        print("----- MENSAGEM (teste) -----\n" + texto + "\n----------------------------")
        return True
    algum, ok_total = False, True
    for nome, canal in (("WhatsApp", _whatsapp), ("WhatsApp Green-API", _greenapi),
                        ("WhatsApp Green-API (grupo Apê)", _greenapi_grupo),
                        ("Telegram", _telegram), ("ntfy", _ntfy)):
        for tentativa in range(3):
            try:
                r = canal(texto)
            except Exception as e:  # noqa: BLE001
                print(f"{nome}: erro ao enviar: {e}")
                r = False
            if r is None:
                break
            algum = True
            if r:
                break
            time.sleep(8 * (tentativa + 1))
        else:
            ok_total = False
            print(f"{nome}: mensagem não enviada após 3 tentativas.")
        if r is not None:
            time.sleep(3)
    if not algum:
        print("Nenhum canal configurado (CallMeBot, Green-API, Telegram ou ntfy): mensagem não enviada.")
        return False
    return ok_total


# Criticidade dita pela Hárpia: fonte oficial e grande evento pesam mais que notícia comercial ou de agenda.
CRITICIDADE = {"FONTE": "alta", "ALTO": "alta", "COMERCIAL+": "alta", "COMERCIAL": "média", "EVENTO": "baixa", "TAG": "baixa"}
ICONE_PRI = {"FONTE": "🔴", "COMERCIAL+": "🟠", "ALTO": "🟡", "COMERCIAL": "🔵", "EVENTO": "⚪", "TAG": "🟣"}


def periodo_do_voo(hora):
    """A Hárpia fala do "voo" da parte do dia em que achou a notícia (horário de São Paulo)."""
    return "madrugada" if hora < 5 else "manhã" if hora < 12 else "tarde" if hora < 18 else "noite"


def fala_da_harpia(itens, periodo):
    """Uma frase curta que abre a mensagem: quantas novidades e a criticidade da mais importante."""
    crit = CRITICIDADE.get(itens[0]["prioridade"], "baixa")  # a lista já vem da mais quente para a mais fria
    if len(itens) == 1:
        return f"No meu voo da {periodo} achei esta notícia de criticidade {crit}:"
    return f"No meu voo da {periodo} achei {len(itens)} novidades. A mais importante é de criticidade {crit}:"


def chamada(itens):
    """Primeira linha da mensagem, a única que aparece na notificação do celular: o nome do evento, não o da Hárpia."""
    t = itens[0]["titulo"].replace("*", "")
    t = t if len(t) <= 110 else t[:110].rsplit(" ", 1)[0] + "…"
    return f"*{t}*" + (f" (+{len(itens) - 1})" if len(itens) > 1 else "")


def dia_br(iso):
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}"


def card_de(titulo):
    ev = evento_e_fase(titulo)[0]
    return ev, ev and (CARDS_FARO.get(ev) or next((c for k, c in CARDS_FARO.items() if k.startswith(ev + " ")), None))  # "lollapalooza" -> card "Lollapalooza Brasil 2027"


LINKS = os.path.join(ESTADO, "links")  # um arquivo por link curto: o nome é o código, dentro vai o endereço da matéria
CURTOS = {}  # endereço da matéria -> link curto do Faro já publicado


def codigo_curto(link, tamanho=6):
    return base64.b32encode(hashlib.sha1(link.encode("utf-8")).digest()).decode().lower()[:tamanho]


def publicar_links():
    """Sobe os links curtos antes da mensagem, para o toque funcionar assim que ela chegar. False = não subiu."""
    git = lambda *a: subprocess.run(["git", "-c", "user.name=radar-bot", "-c", "user.email=radar-bot@users.noreply.github.com", *a],  # noqa: E731
                                    cwd=AQUI, capture_output=True, text=True, timeout=25).returncode == 0
    git("add", "estado/links")
    if not git("diff", "--cached", "--quiet", "--", "estado/links"):
        git("commit", "-m", "radar: links curtos", "--", "estado/links")
    for _ in range(2):
        if git("diff", "--quiet", "@{u}", "--", "estado/links"):  # o GitHub já tem todos
            return True
        if not (git("pull", "--rebase", "--autostash") and git("push")):
            git("rebase", "--abort")
            time.sleep(3)
    return git("diff", "--quiet", "@{u}", "--", "estado/links")


def encurtar(itens):
    """Troca o link das matérias pelo curto do Faro (Pedro, 28/12/2026). Se não der para publicar, a mensagem sai com o link de sempre."""
    if os.environ.get("LINK_CURTO", "").strip() != "1" or TESTE:
        return
    prontos = {}
    try:
        os.makedirs(LINKS, exist_ok=True)
        for link in {n.get("linkReal") or n.get("link") for n in itens} - {None, ""} - set(CURTOS):
            for tam in (6, 9, 12):  # código já usado por outro endereço: usa um maior
                cod = codigo_curto(link, tam)
                arq = os.path.join(LINKS, cod)
                if not os.path.exists(arq):
                    with open(arq, "w", encoding="utf-8", newline="\n") as f:
                        f.write(link + "\n")
                with open(arq, encoding="utf-8") as f:
                    if f.read().strip() == link:
                        prontos[link] = f"{FARO}/n/{cod}"
                        break
        if not prontos or publicar_links():
            CURTOS.update(prontos)
        else:
            print("Link curto: não publicou; a mensagem vai com o link da matéria.")
    except Exception as e:  # noqa: BLE001
        print(f"Link curto: falhou ({type(e).__name__}); a mensagem vai com o link da matéria.")


def link_da_materia(n):
    link = n.get("linkReal") or n["link"]
    return CURTOS.get(link, link)


def sobre_card(n):
    """Linhas do item: data, local e porte do card do Faro, e o link do card no lugar do link enorme do Google (Pedro, 16/12/2026).
    Sem card, vai o link real da matéria quando o monitor achou; senão o do Google."""
    card = card_de(n["titulo"])[1]
    if not card:
        return "", link_da_materia(n)
    ini, fim = card.get("inicio"), card.get("fim")
    data = "data a definir" if not ini else dia_br(ini) if not fim or fim == ini else f"{dia_br(ini)[:5]} a {dia_br(fim)}"
    info = " · ".join(x for x in ["📅 " + data, card.get("local"), card.get("porte") and "porte " + card["porte"]] if x)
    return info, f"{FARO}/evento?id={urllib.parse.quote(str(card['id']))}"


def agrupar(itens):
    """Notícias do mesmo evento viram um item só no resumo (Pedro, 16/12/2026). A ordem é a do primeiro item, o mais quente."""
    grupos, por_ev = [], {}
    for n in itens:
        ev = evento_e_fase(n["titulo"])[0]
        if ev in por_ev:
            por_ev[ev].append(n)
            continue
        grupos.append([n])
        if ev:
            por_ev[ev] = grupos[-1]
    return grupos


def item_do_resumo(g, max_manchetes=5):
    info, link = sobre_card(g[0])
    if len(g) == 1:
        return f"• {g[0]['titulo']}\n  " + (f"{info}\n  " if info else "") + link
    ev, card = card_de(g[0]["titulo"])
    nome = re.split(r"\s[·:|–—]\s", card["nome"])[0] if card else ev.title()
    linhas = [f"• *{nome}* · {len(g)} notícias"]
    for n in g[:max_manchetes]:  # com card, um link só (o do card); sem card, cada manchete leva o seu
        linhas.append(f"  – {n['titulo']}" + ("" if card else f"\n    {link_da_materia(n)}"))
    if len(g) > max_manchetes:
        linhas.append(f"  – e mais {len(g) - max_manchetes} no Faro")
    return "\n".join(linhas + ([f"  {info}"] if info else []) + ([f"  {link}"] if card else []))


HORAS_RESUMO = (8, 17)  # o que não é crítico vai junto nestes horários (pedido de Pedro, 16/12/2026); o crítico continua na hora


def ultimo_resumo(agora_sp):
    """O último horário de resumo que já passou (hoje ou ontem)."""
    return max(m for m in (agora_sp.replace(hour=h, minute=0, second=0, microsecond=0) - timedelta(days=d) for h in HORAS_RESUMO for d in (0, 1))
               if m <= agora_sp)


def avisar(novos, vistos, alertas, agora_sp=None):
    """Apura o que chegou, manda o crítico na hora e guarda o resto na fila (naFila) para o resumo das 8h e das 17h. Devolve False se algo não saiu."""
    agora_sp = agora_sp or datetime.now(SP_TZ)
    ok = True
    if novos:
        carregar_nomes()
        apurar(novos, vistos, alertas)
        vai = lambda n: n["prioridade"] in AVISA_CELULAR and not n.get("silenciada") and not n.get("repetida")  # noqa: E731
        msgs = montar_mensagens([n for n in novos if n["prioridade"] == "CRITICO"], agora_sp)
        ok = all(enviar(m) for m in msgs) if msgs else True
        for n in novos:
            n["enviado"] = ok and vai(n) and n["prioridade"] == "CRITICO"
            if vai(n) and n["prioridade"] != "CRITICO":
                n["naFila"] = True
        alertas.extend(novos)
    marco = ultimo_resumo(agora_sp).isoformat()
    if vistos.get("resumoEm", "") < marco:
        fila = [a for a in alertas if a.get("naFila")]
        if fila and not novos:
            carregar_nomes()  # para a mensagem trazer data, local e porte do card
        msgs = montar_mensagens(fila, agora_sp)
        saiu = all(enviar(m) for m in msgs) if msgs else True
        if saiu:
            for a in fila:
                a["enviado"] = True
                a.pop("naFila")
            vistos["resumoEm"] = marco
        ok = ok and saiu
    return ok


class Mensagem(str):
    """O texto de sempre, com o quadro (HTML) da imagem que vai junto. Continua sendo str: os outros canais nem percebem."""
    quadro = None
    _png = None

    def png(self):
        if self.quadro:
            self._png = self._png or imagem.gerar(self.quadro)
        return self._png


def com_quadro(texto, fazer):
    """A mensagem com a imagem. Data ou card estranho derruba só a imagem, nunca o aviso."""
    m = Mensagem(texto)
    try:
        m.quadro = fazer()
    except Exception as erro:  # noqa: BLE001
        print(f"Imagem: quadro não montado ({type(erro).__name__}).")
    return m


def dados_do_item(g):
    """Nome, data, local e porte para a imagem: do card do Faro; sem card, do título da agenda ("Nome · 10/01/2027 · Local")."""
    n = g[0]
    d = {"nome": n["titulo"], "manchete": n["titulo"], "fonte": n["fonte"], "rotulo": re.sub(r"^\W+", "", n["rotulo"]), "n": len(g)}
    card = card_de(n["titulo"])[1]
    if card:
        return dict(d, nome=re.split(r"\s[·:|–—]\s", card["nome"])[0], inicio=card.get("inicio"), fim=card.get("fim"), local=card.get("local"), porte=card.get("porte"))
    p = n["titulo"].split(" · ")
    dias = re.findall(r"(\d\d)/(\d\d)(?:/(\d{4}))?", p[1]) if len(p) > 2 else []
    if not dias or not dias[-1][2]:
        return d
    ano = int(dias[-1][2])
    iso = lambda x: f"{x[2] or ano - (x[1] > dias[-1][1])}-{x[1]}-{x[0]}"  # noqa: E731
    return dict(d, nome=p[0], manchete=p[0], inicio=iso(dias[0]), fim=iso(dias[-1]), local=p[2].removesuffix(", São Paulo"))


def montar_mensagens(novos, agora_dt=None):
    agora_dt = agora_dt or datetime.now(SP_TZ)
    agora, periodo = agora_dt.strftime("%d/%m %H:%M"), periodo_do_voo(agora_dt.hour)
    novos = [x for x in novos if not x.get("silenciada") and not x.get("repetida") and x["prioridade"] in AVISA_CELULAR]  # tag desligada; repetida na apuração; pequeno fica só no Faro
    encurtar([n for n in novos if not card_de(n["titulo"])[1]])  # com card, o link já é o do Faro
    msgs = []
    for n in [x for x in novos if x["prioridade"] == "CRITICO"]:
        info, link = sobre_card(n)
        msgs.append(com_quadro(f"🚨 {chamada([n])}\n*Faro · ALERTA CRÍTICO* · {agora}\n\nNo meu voo da {periodo} vi algo urgente.\n{n['fonte']}\n{info + chr(10) if info else ''}{link}\n\n"
                    "Se houver data: criar regra de proteção no Climber agora.", lambda: imagem.quadro_critico(dados_do_item([n]), agora)))  # noqa: B023
    resto = [x for x in novos if x["prioridade"] not in ("CRITICO", "REGISTRO")]
    resto.sort(key=lambda x: ORDEM.index(x["prioridade"]))
    grupos = agrupar(resto)
    for i in range(0, len(grupos), MAX_POR_MENSAGEM):
        bloco = grupos[i:i + MAX_POR_MENSAGEM]
        parte_info = f" · parte {i // MAX_POR_MENSAGEM + 1}" if len(grupos) > MAX_POR_MENSAGEM else ""
        linhas = [f"🎫 {chamada([g[0] for g in bloco])}", f"🦅 *Hárpia · Faro* · {agora}{parte_info}"]
        if i == 0:
            linhas.append(fala_da_harpia(resto, periodo))
        rotulo = None
        for g in bloco:
            n = g[0]  # o grupo fica sob o rótulo da notícia mais quente dele
            if n["rotulo"] != rotulo:
                rotulo = n["rotulo"]
                linhas.append(f"\n{ICONE_PRI.get(n['prioridade'], '•')} *{n['rotulo'].lstrip('🎫🎤🏨💼🆕🏷️ ')}*")
            linhas.append(item_do_resumo(g))
        itens = lambda: [dados_do_item(g) for g in bloco]  # noqa: B023,E731
        msgs.append(com_quadro("\n".join(linhas), lambda: imagem.quadro_unica(itens()[0], agora) if len(bloco) == 1  # noqa: B023
                               else imagem.quadro_resumo(itens(), sum(map(len, bloco)), periodo, agora, agora_dt.date())))  # noqa: B023
    return msgs


def agenda_grande(x):
    """Evento da agenda que merece o celular: público grande ou estádio/arena. O agenda.py já filtra a partir de 3 mil; aqui o corte é o do WhatsApp."""
    return (x.get("publico") or 0) >= PUBLICO_AVISO or tem(" " + norm(x.get("local") or "") + " ", LOCAIS_AVISO)


def da_agenda(vistos, novos, recentes, alertas):
    """Evento novo e grande que o agenda.py achou em bilheteria ou calendário: avisa no celular e vai com data e local para virar card no Faro.

    Na primeira carga da agenda (marcada com "carga") os eventos só viram card: não manda centenas de mensagens de uma vez.
    """
    fila, avisos = [x for x in carregar(AGENDA_NOVOS, []) if x["em"] > vistos.get("agendaAte", "")], 0
    for x in fila:
        ini, fim = (d[8:] + "/" + d[5:7] + "/" + d[:4] for d in (x["inicio"], x["fim"]))
        dias = ", ".join(d[8:] + "/" + d[5:7] for d in x["dias"]) + "/" + x["fim"][:4] if x.get("dias") else ini + (" a " + fim if fim != ini else "")
        titulo = f"{x['nome']} · {dias} · {', '.join(v for v in (x.get('local'), x.get('cidade')) if v)}"
        avisa = avisos < MAX_AGENDA_AVISO and agenda_grande(x) and not x.get("carga") and not any(mesma_noticia((assunto(x["nome"])[0], "", set(), assunto(x["nome"])[3]), r) for r in recentes if r[0] and not r[1])
        reg = {"id": ("agenda:" + x["id"])[:120], "titulo": titulo[:260], "fonte": x.get("fonteNome") or "Agenda", "link": x.get("url"), "publicado": x["em"], "prioridade": "FONTE" if avisa else "REGISTRO",
               "rotulo": "🆕 Evento novo na agenda" if avisa else "Registro (sem aviso)", "busca": "agenda do estado", "detectadoEm": datetime.now(timezone.utc).isoformat()}
        if x.get("m") in ("3550308", "3548500"):  # capital e Santos, onde a Apê tem unidade: vira card
            reg["evento"] = {k: v for k, v in {"nome": x["nome"], "inicio": x["inicio"], "fim": x["fim"], "dias": x.get("dias"), "local": x.get("local") or "", "tipo": x.get("tipo") or "", "participantes": x.get("publico"), "hora": x.get("hora")}.items() if v is not None}
        avisos += avisa
        (novos if avisa else alertas).append(reg if avisa else dict(reg, enviado=False))
        recentes.append(assunto(x["nome"]))
    if fila:
        vistos["agendaAte"] = max(x["em"] for x in fila)


def main():
    vistos = carregar(VISTOS, {"chaves": [], "iniciado": False})
    alertas = carregar(ALERTAS, [])
    conhecidas = set(vistos["chaves"])
    primeira = not vistos.get("iniciado")

    grupo = os.environ.get("GRUPO") or ["a", "b", "c", "d", "e"][(int(time.time() // 600)) % 5]
    # As buscas por artista vêm por último: o que as buscas gerais avisariam no celular já foi avisado antes de virar registro.
    artistas = {consulta_artista(n): n for n in ARTISTAS} if grupo == "a" else {}
    tags = tags_mod.carregar()
    das_tags = tags.buscas() if tags else {}
    vez = list(das_tags)
    if len(vez) > MAX_BUSCAS_TAG:  # muitas tags próprias: revezam
        i = int(time.time() // 600) * MAX_BUSCAS_TAG % len(vez)
        vez = (vez + vez)[i:i + MAX_BUSCAS_TAG]
    consultas = BUSCAS["sempre"] + BUSCAS[grupo] + vez + list(artistas)
    limite = datetime.now(timezone.utc) - timedelta(hours=JANELA_H)
    novos, erros, buscas_link = [], 0, 0
    # Registro de artista não conta como "já avisado" para as buscas gerais
    recentes = [assunto(a["titulo"]) for a in alertas[-300:] if not a.get("artista")]
    recentes_artista = [palavras(a["titulo"]) for a in alertas[-300:]]
    grupo_de = {c: g for g, lista in BUSCAS.items() for c in lista}
    for c in consultas:
        try:
            itens = buscar(c)
            for it in itens:
                it["grupo"] = grupo_de.get(c)
        except Exception as e:  # noqa: BLE001
            erros += 1
            print(f"Falha na busca '{c}': {e}")
            continue
        for it in itens:
            if it["pub"] and it["pub"] < limite:
                continue
            k = chave(it["titulo"])
            if not k or k in conhecidas:
                continue
            artista = artistas.get(c)
            if artista and not fala_da_venda(it["titulo"], artista):
                continue
            conhecidas.add(k)
            vistos["chaves"].append(k)
            cl = ("REGISTRO", "Ingressos e turnê") if artista else classificar(it)
            if not cl and tags and any(i.startswith("p-") for i in tags.de(it["titulo"])):
                cl = ("REGISTRO", "Registro (sem aviso)")  # o filtro de sempre descartaria, mas o time criou uma tag para isto
            if not cl:
                continue
            pw, assun = palavras(it["titulo"]), assunto(re.sub(r"\s+-\s+[^-]+$", "", it["titulo"]))
            # Na venda de um mesmo show as manchetes se parecem ("abre", "esgota", "data extra"): só corta as quase iguais
            if any(parecido(pw, r) for r in recentes_artista) if artista else any(mesma_noticia(assun, r) for r in recentes):
                continue  # mesma notícia em outro site
            recentes_artista.append(pw)
            if not artista:
                recentes.append(assun)
            reg = {
                "id": k[:80], "titulo": re.sub(r"\s+-\s+[^-]+$", "", it["titulo"]),
                "fonte": it["fonte"], "fonteUrl": it.get("fonteUrl", ""), "link": it["link"],
                "publicado": it["pub"].isoformat() if it["pub"] else None,
                "prioridade": cl[0], "rotulo": cl[1], "busca": it["busca"],
                "detectadoEm": datetime.now(timezone.utc).isoformat(),
            }
            if len(cl) > 2 and cl[2]:
                reg["tipoAlerta"] = cl[2]
            if artista:
                reg["artista"] = artista
            elif anuncio_de_evento(reg["titulo"]) and reg.get("tipoAlerta") != "ruptura":
                reg["anuncio"] = True
            # Imagem da matéria: só para o que importa e no máximo MAX_LINKS_REAIS por execução (1 consulta cada)
            if (cl[0] != "REGISTRO" or reg.get("tipoAlerta") == "ruptura") and buscas_link < MAX_LINKS_REAIS:
                buscas_link += 1
                reg.update(resolver_link(reg["titulo"]) or link_no_site(reg["titulo"], reg["fonteUrl"]))
                time.sleep(1)
            novos.append(reg)
        time.sleep(PAUSA["s"])

    print(f"Grupo {grupo}: {len(consultas)} buscas, {erros} falhas, {len(novos)} novidades relevantes.")
    # Fontes oficiais (agendas de produtoras, casas, pavilhões e Interlagos): a cada ~30 min
    if os.environ.get("FONTES") == "1" or int(time.time() // 600) % 3 == 0:
        try:
            import fontes
            agora_iso = datetime.now(timezone.utc).isoformat()
            f_alerta, f_reg, rel = fontes.checar(os.path.join(AQUI, "estado", "fontes_vistos.json"), alertas, agora_iso)
            for r in rel:
                print("Fonte", r.get("fonte"), r.get("itens", ""), r.get("erro", ""))
            print(f"Fontes oficiais: {len(f_alerta)} novas com aviso, {len(f_reg)} só registro.")
            novos.extend(f_alerta)
            alertas.extend(dict(x, enviado=False) for x in f_reg)
        except Exception as e:  # noqa: BLE001
            print(f"Fontes oficiais: falhou ({e})")
    da_agenda(vistos, novos, recentes, alertas)
    novos.extend(da_cidade(vistos, recentes, conhecidas, tags))
    aplicar_tags(novos, tags)
    if os.environ.get("ENVIAR_TESTE") == "1":
        enviar("✅ *Teste do Faro.* Se você recebeu esta mensagem, este canal está funcionando.")
    if primeira and not TESTE:
        # Enquanto nenhum canal estiver configurado, só registra (o Claude usa o registro no Radar).
        # Quando o primeiro aviso sair, marca como iniciado e passa a mandar as novidades.
        if enviar("✅ *Faro ativado.* A partir de agora você recebe aqui os anúncios novos de "
                  "shows, feiras e eventos em São Paulo, 24 horas por dia. Alertas do megashow da Paulista chegam na hora."):
            vistos["iniciado"] = True
        for n in novos:
            n["enviado"] = False
        alertas.extend(novos)
    elif not avisar(novos, vistos, alertas):
        print("Atenção: alguma mensagem não foi enviada.")

    vistos["chaves"] = vistos["chaves"][-MAX_VISTOS:]
    vistos["ultimaExecucao"] = datetime.now(timezone.utc).isoformat()
    salvar(VISTOS, vistos)
    salvar(ALERTAS, alertas[-MAX_ALERTAS:])
    if erros == len(consultas):
        sys.exit("Todas as buscas falharam.")


if __name__ == "__main__":
    main()
