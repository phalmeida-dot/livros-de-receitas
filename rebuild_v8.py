import json, os, re, html, unicodedata, http.server, threading, socketserver
from playwright.sync_api import sync_playwright

REPO = "/workspace/livros-de-receitas"

# ==============================================================================
# V8 COMPREHENSIVE PORTUGUESE OCR CLEANER (ALL 7 BOOKS)
# ==============================================================================
EXACT_TYPOS = [
    (r'\b0vos\b', 'ovos'),
    (r'\b6gua\b', 'água'),
    (r'\b1imao\b', 'limão'),
    (r'\b1xfcara\b', '1 xícara'),
    (r'\b1sxicara\b', '1 xícara'),
    (r'\b1icolher\b', '1 colher'),
    (r'\b1iquilo\b', '1 quilo'),
    (r'\b6iovosou\b', '6 ovos ou'),
    (r'\b45gramasdefer\b', '45 gramas de fermento'),
    (r'\b2coposgrandes\b', '2 copos grandes'),
    (r'\b6e1/2\b', '6 e 1/2'),
    (r'\bV\s+colher\s*\(ch[aá]\)', '1/2 colher (chá)'),
    (r'\bscemiba\b', ''),
    (r'\bAGARTO AO VINAGRETE\b', 'LAGARTO AO VINAGRETE'),
    (r'\bvinggrete\b', 'vinagrete'),
    (r'\bvinagrs\s+esal\b', 'vinagre e sal'),
    (r'\bcoldoar\b', 'colocar'),
    (r'\bjatias\b', 'fatias'),
    (r'\bpresençado\s+gluten\s+seri\b', 'presença do glúten ser'),
    (r'\bnutriti-\s*VO\b', 'nutritivo'),
    (r'\bofermento\b', 'o fermento'),
    (r'\bafarinhade\b', 'a farinha de'),
    (r'\bafarinha\b', 'a farinha'),
    (r'\bdeagua\b', 'de água'),
    (r'\bdefarinha\b', 'de farinha'),
    (r'\bdesal\b', 'de sal'),
    (r'\bdofogo\b', 'do fogo'),
    (r'\bdeleite\b', 'de leite'),
    (r'\bdaleite\b', 'de leite'),
    (r'\bamanteiga\b', 'a manteiga'),
    (r'\besal\b', 'e sal'),
    (r'\bemargarina\b', 'e margarina'),
    (r'\bdapanela\b', 'da panela'),
    (r'\bnaforma\b', 'na forma'),
    (r'\bnoforno\b', 'no forno'),
    (r'\bnoformo\b', 'no forno'),
    (r'\bdofermento\b', 'do fermento'),
    (r'\beafarinha\b', 'e a farinha'),
    (r'\bcomsal\b', 'com sal'),
    (r'\basal\b', 'o sal'),
    (r'\b(sove|deixe|coloque|misture|trabalhe|abra|corte|estique|enrole|divida|passe|polvilhe|cubra|junte|retire|leve)\s+amassa\b', r'\1 a massa'),
]

ACCENT_MAP = {
    "biologico": "biológico", "biologica": "biológica", "biologicos": "biológicos",
    "calorico": "calórico", "calorica": "calórica",
    "acucar": "açúcar", "açucar": "açúcar", "acucares": "açúcares",
    "xicara": "xícara", "xicaras": "xícaras",
    "oleo": "óleo", "oleos": "óleos",
    "agua": "água", "aguas": "águas",
    "pao": "pão", "paes": "pães", "paozinho": "pãozinho", "paozinhos": "pãozinhos", "paezinhos": "pãezinhos",
    "ate": "até", "tambem": "também", "nao": "não", "sao": "são", "entao": "então",
    "po": "pó", "so": "só", "ja": "já", "cha": "chá", "cafe": "café",
    "voce": "você", "voces": "vocês", "tres": "três", "apos": "após", "atras": "atrás",
    "atraves": "através", "alias": "aliás", "alem": "além", "porem": "porém",
    "ninguem": "ninguém", "alguem": "alguém", "estao": "estão", "serao": "serão", "terao": "terão",
    "podera": "poderá", "devera": "deverá", "fara": "fará", "estara": "estará", "ficara": "ficará",
    "limao": "limão", "feijao": "feijão", "macarrao": "macarrão", "camarao": "camarão",
    "requeijao": "requeijão", "pimentao": "pimentão", "manjericao": "manjericão", "oregano": "orégano",
    "espatula": "espátula", "plastico": "plástico", "plastica": "plástica", "plasticos": "plásticos",
    "liquido": "líquido", "liquida": "líquida", "liquidos": "líquidos",
    "medio": "médio", "media": "média", "ultimo": "último", "ultima": "última",
    "unico": "único", "unica": "única", "facil": "fácil", "dificil": "difícil", "util": "útil",
    "proposito": "propósito",
    "porcao": "porção", "porçao": "porção", "porcoes": "porções", "porçoes": "porções",
    "funcao": "função", "funçao": "função", "funcoes": "funções", "funçoes": "funções",
    "formacao": "formação", "formaçao": "formação",
    "conservacao": "conservação", "conservaçao": "conservação",
    "preparacao": "preparação", "preparaçao": "preparação",
    "fermentacao": "fermentação", "fermentaçao": "fermentação",
    "ebulicao": "ebulição", "ebuliçao": "ebulição",
    "grao": "grão", "graos": "grãos", "pressao": "pressão", "sabao": "sabão", "coracao": "coração",
    "hortela": "hortelã", "amendoa": "amêndoa", "amendoas": "amêndoas",
    "maca": "maçã", "macas": "maçãs", "pessego": "pêssego", "pessegos": "pêssegos",
    "maracuja": "maracujá", "guarana": "guaraná", "mamao": "mamão", "melao": "melão",
    "abobora": "abóbora", "aboboras": "abóboras", "brocolis": "brócolis", "rucula": "rúcula",
    "agriao": "agrião", "salmao": "salmão", "file": "filé", "pure": "purê", "pate": "patê",
    "pave": "pavê", "sufle": "suflê", "fricasse": "fricassê",
    "numero": "número", "minimo": "mínimo", "maximo": "máximo",
    "rapido": "rápido", "rapida": "rápida", "pratico": "prático", "pratica": "prática",
    "otimo": "ótimo", "otima": "ótima", "pessimo": "péssimo", "delicia": "delícia",
    "proteina": "proteína", "proteinas": "proteínas", "periodo": "período", "metodo": "método",
    "conteudo": "conteúdo", "saude": "saúde", "acido": "ácido", "acida": "ácida",
    "basico": "básico", "basica": "básica", "tecnico": "técnico", "tecnica": "técnica",
    "eletrico": "elétrico", "eletrica": "elétrica", "domestico": "doméstico", "domestica": "doméstica",
    "metalico": "metálico", "ceramica": "cerâmica", "fogao": "fogão", "pedaco": "pedaço", "pedacos": "pedaços",
}

ACCENT_RE = re.compile(r'\b(' + '|'.join(sorted(ACCENT_MAP.keys(), key=len, reverse=True)) + r')\b', re.I)

def _match_case(orig, repl):
    if orig.isupper(): return repl.upper()
    if orig[0].isupper(): return repl[0].upper() + repl[1:]
    return repl

def clean_pt_ocr(text):
    if not text: return text
    s = str(text)
    for pat, rep in EXACT_TYPOS:
        s = re.sub(pat, rep, s, flags=re.I)
    s = re.sub(
        r'\b(\d+(?:[.,/]\d+)?)(colheres|colher|xicaras|xícaras|xicara|xícara|copos|copo|ovos|ovo|tabletes|tablete|gramas|grama|quilos|quilo|pacotes|pacote|envelopes|envelope|latas|lata|caixas|caixa|paes|pães|pao|pão|dentes|dente|folhas|folha|pitadas|pitada|litros|litro|fatias|fatia|rodelas|rodela|unidades|unidade|pedacos|pedaços|gemas|gema|claras|clara)\b',
        r'\1 \2', s, flags=re.I
    )
    s = ACCENT_RE.sub(lambda m: _match_case(m.group(0), ACCENT_MAP[m.group(0).lower()]), s)
    s = re.sub(r'  +', ' ', s).strip()
    return s

# Start local static server + Chromium for REAL pixel measurement!
class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw): super().__init__(*a, directory=REPO, **kw)
    def log_message(self, *a): pass

_httpd = socketserver.TCPServer(("127.0.0.1", 0), _QuietHandler)
_PORT = _httpd.server_address[1]
threading.Thread(target=_httpd.serve_forever, daemon=True).start()

_pw = sync_playwright().start()
_browser = _pw.chromium.launch(headless=True, executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
_ctx = _browser.new_context(viewport={"width": 1200, "height": 900})
_page = _ctx.new_page()
_page.goto(f"http://127.0.0.1:{_PORT}/index.html", wait_until="networkidle")
_page.evaluate("""() => {
  const host = document.createElement('div');
  host.id = '__v8_host';
  host.style.cssText = 'position:fixed;left:-9999px;top:0;width:559px;height:794px;overflow:hidden;visibility:hidden;';
  document.body.appendChild(host);
  window.__measureSheet = (html) => {
    host.innerHTML = html;
    const sheet = host.querySelector('.exp-sheet');
    if (!sheet) return { ok: true, overflow: 0, fill: 1 };
    const overflow = Math.round(sheet.scrollHeight - sheet.clientHeight);
    let maxBottom = 0;
    const sRect = sheet.getBoundingClientRect();
    for (const ch of sheet.children) {
      if (ch.classList.contains('exp-pgn') || ch.classList.contains('exp-wm-wrap')) continue;
      const r = ch.getBoundingClientRect();
      if (r.bottom - sRect.top > maxBottom) maxBottom = r.bottom - sRect.top;
    }
    const fill = Math.min(1, Math.max(0, (maxBottom - 24) / (794 - 64)));
    return { ok: overflow <= 0, overflow, fill };
  };
}""")

def _measure(h):
    return _page.evaluate("(h) => window.__measureSheet(h)", h)


def esc(s):
    return html.escape(str(s or ""))

def norm_s(s):
    s = unicodedata.normalize("NFD", str(s or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r'\s+', ' ', s).strip()

# --- WATERCOLOR DISH MAPPER ---
WC_RULES = [
    (r"cenoura", ["bolo_cenoura", "bolo_choc"]),
    (r"fuba|milho|broa", ["bolo_fuba", "broa_fuba"]),
    (r"laranja|limao|maracuja", ["bolo_laranja", "torta_limao"]),
    (r"ingles|fruta|natal|panetone|panettone", ["bolo_frutas", "panetone"]),
    (r"pao.?de.?lo|esponja|simples|fofinho|branco", ["pao_de_lo", "bolo_coco"]),
    (r"coco|gelado|prestigio|toalha", ["bolo_coco", "cocada"]),
    (r"rocambole", ["rocambole", "pao_de_lo"]),
    (r"maca|banana|cuca|aveia|canela", ["bolo_maca", "bolo_frutas"]),
    (r"chocolate|brigadeiro|nescau|cacau|nega maluca|preto|bombom|floresta", ["bolo_choc", "brigadeiro", "pave_mousse"]),
    (r"pudim|manjar|flan|quindim|maria mole|bombocado", ["pudim", "cocada"]),
    (r"torta.*limao|limao.*torta|suspiro|merengue", ["torta_limao", "torta_morango"]),
    (r"morango|holandesa|alema|paulista|uva|pessego|abacaxi|cheese|ricota", ["torta_morango", "pave_mousse"]),
    (r"pave|mousse|cassata|sorvete|sorvetao|charlote|espuma|gelatina|sensacao", ["pave_mousse", "torta_morango"]),
    (r"pao de mel|alfajor", ["pao_de_mel", "bolo_choc"]),
    (r"brigadeiro|beijinho|docinho|cajuzinho|olho de sogra|casadinho|marrom|mulatinho", ["brigadeiro", "cocada"]),
    (r"rosquinha|biscoit|bolacha|sequilho|beliscao|mantecau|crostoli|grostoli|cueca|estrela|palito", ["rosquinha", "panetone"]),
    (r"cocada|rapadura|pe de moleque|amendoim|doce de leite|doce|arroz doce|sagu|papos", ["cocada", "compota"]),
    (r"geleia|compota|mamao|abobora|acerola|goiabada", ["compota", "cocada"]),
    (r"pao de forma|forma|pulman|sanduiche", ["pao_forma", "pao_artesanal"]),
    (r"frances|d'agua|dagua|agua|italiano|caseiro|sirio", ["pao_frances", "pao_artesanal"]),
    (r"integral|centeio|germe|aveia|soja|farelo|grao", ["pao_integral", "pao_artesanal"]),
    (r"pao de queijo|queijo|polvilho|vento|tapioca|minuto", ["pao_queijo", "rosquinha"]),
    (r"croissant|brioche|nata|leite", ["croissant", "rosca_doce"]),
    (r"rosca|pao doce|tranca|recheado", ["rosca_doce", "croissant"]),
    (r"pao|paezinho|paes|ferment|trigo|farinha|forno", ["pao_artesanal", "pao_forma", "pao_frances"]),
    (r"empada|empadao|pastelao", ["empada", "torta_frango"]),
    (r"pastel|risole", ["pastel", "croquete"]),
    (r"esfiha|esfira", ["esfiha", "enroladinho"]),
    (r"croquete|bolinho|almondega|kibe|quibe|coxinha", ["croquete", "pastel"]),
    (r"pizza|focaccia|bauru|misto", ["pizza", "enroladinho"]),
    (r"quiche|abobrinha|espinafre|cebola|palmito|brocolis|escarola|couve", ["quiche", "torta_frango"]),
    (r"enroladinho|salsicha|presunto|fiambre|bacon", ["enroladinho", "esfiha"]),
    (r"pate|pasta|antepasto|maionese|molho|tartaro", ["pate", "salada_berinjela"]),
    (r"torta.*salg|torta.*frango|torta.*carne|torta.*atum|torta.*bacalhau|torta.*liquidificador|torta.*rapida", ["torta_frango", "quiche", "empada"]),
    (r"lagarto|carne|file|lombo|tender|barreado|brachola|strogonoff|bife|costela|mussaka|torresmo", ["carne_assada", "feijao_tropeiro"]),
    (r"frango|galinha|ave|peito|moela|supremo|bobo", ["frango_assado", "torta_frango"]),
    (r"peixe|bacalhau|camarao|atum|sardinha|dourado|muqueca|moqueca|salmao", ["peixe_moqueca", "salada_berinjela"]),
    (r"lasanha|lazanha|macarrao|canelone|fetutine|panqueca|massa|rondelli", ["lasanha", "nhoque"]),
    (r"nhoque|batata|mandioca|mandioquinha|inhame|cara", ["nhoque", "salada_berinjela"]),
    (r"arroz", ["arroz_grega", "feijao_tropeiro"]),
    (r"feijao|farofa|virado|tropeiro", ["feijao_tropeiro", "arroz_grega"]),
    (r"sopa|caldo|creme|consome", ["sopa_caldo", "pate"]),
    (r"salada|berinjela|legume|hortalica|moranga|salpicao", ["salada_berinjela", "cesta_ervas"]),
    (r"batida.*morango|morango.*batida|coquetel|ros[eê]", ["batida_morango", "ponche"]),
    (r"batida|abacaxi|pessego|goiabada|amendoim|sonho de valsa", ["batida_coco", "batida_morango"]),
    (r"licor", ["licor", "ponche"]),
    (r"ponche|refresco|limonada|suco|meias de seda", ["ponche", "batida_coco"]),
    (r"cafe|cha|chocolate quente", ["cafe_cha", "batida_morango"]),
    (r"medida|peso|equivalente|tabela|formulacao", ["medidas", "balanca"]),
    (r"higiene|armazenamento|congelamento|conservacao|dica|roda|introducao|agradecimento|sumario|referencia", ["cesta_ervas", "trigo", "balanca"]),
]
FALLBACK_POOL = {
    "doces": ["bolo_choc", "pudim", "torta_limao", "rosquinha", "bolo_fuba", "pave_mousse"],
    "salgados": ["torta_frango", "empada", "carne_assada", "frango_assado", "lasanha", "croquete"],
    "paes": ["pao_artesanal", "pao_forma", "pao_frances", "pao_integral", "pao_queijo", "broa_fuba"],
    "geral": ["cesta_ervas", "trigo", "medidas", "balanca"],
}
_last_wc = None
def pick_wc(title, category="geral", idx=0):
    global _last_wc
    t = norm_s(title + " " + category)
    cands = None
    for pat, pool in WC_RULES:
        if re.search(pat, t):
            cands = pool; break
    if not cands:
        key = "doces" if "doce" in t or "bolo" in t else ("paes" if "pao" in t or "panif" in t else ("salgados" if "salg" in t else "geral"))
        cands = FALLBACK_POOL[key]
    choice = cands[idx % len(cands)]
    if choice == _last_wc and len(cands) > 1:
        choice = cands[(idx + 1) % len(cands)]
    _last_wc = choice
    return f"./assets/illus-wc/{choice}.jpg"

COZ_FIXES = {
    "bacalhduyescbrrer": "bacalhau e escorrer", "ingmptica": "ingrediente", "xlçdra": "xícara",
    "Espalhdfsobri": "Espalhar sobre", "knnbryusmanteigo": "com manteiga", "ummplho": "um molho",
    "farihlssdearig": "farinha de trigo", "fermynto": "fermento", "duas/oranjas": "duas laranjas",
    "caldo da& limoes": "caldo de 2 limões", "farinneu": "farinha", "peito de pango": "peito de frango",
    "Comcamarao,": "com Camarão", "batatos": "batatas", "Y kg de bacalhau": "1/2 kg de bacalhau",
    "h kg de": "1/2 kg de", "al Ardee": "amassada", "detudkobceld": "",
}

def clean_text_line(s):
    s = clean_pt_ocr(s)
    s = str(s or "").strip()
    if not s: return ""
    if re.search(r'(quuessw|leuuess|jeuuess|opezij|opezie|camscanner|leuueosueg)', s, re.I):
        return ""
    for k, v in COZ_FIXES.items():
        s = s.replace(k, v)
    s = re.sub(r'[|{}<>@#€]', '', s)
    s = re.sub(r'\b0\s+(?=[a-záéíóúâêôãõç])', 'o ', s)
    s = re.sub(r'\bO\s+(?=[a-záéíóúâêôãõç])', 'o ', s)
    s = re.sub(r'\bOS\b', 'os', s)
    s = re.sub(r'\bOVOS\b', 'ovos', s)
    s = re.sub(r'\bOVO\b', 'ovo', s)
    s = re.sub(r'\bPâo\b', 'Pão', s)
    s = re.sub(r'\bpâo\b', 'pão', s)
    s = re.sub(r'\bpaes\b', 'pães', s)
    s = re.sub(r'\bPaes\b', 'Pães', s)
    s = re.sub(r'\bPAES\b', 'PÃES', s)
    s = re.sub(r'\bPAO\b', 'PÃO', s)
    s = re.sub(r'\bMaça\b', 'Maçã', s)
    s = re.sub(r'\bmaça\b', 'maçã', s)
    s = re.sub(r'\baçucar\b', 'açúcar', s)
    s = re.sub(r'\bAçucar\b', 'Açúcar', s)
    s = re.sub(r'\bagua\b', 'água', s)
    s = re.sub(r'\bAgua\b', 'Água', s)
    s = re.sub(r'\bôleo\b', 'óleo', s)
    s = re.sub(r'\b6leo\b', 'óleo', s)
    s = re.sub(r'\bnâo\b', 'não', s)
    s = re.sub(r'\bsâo\b', 'são', s)
    s = re.sub(r'\bmâos\b', 'mãos', s)
    s = re.sub(r'\bpressao\b', 'pressão', s)
    s = re.sub(r'\bxicaras?\b', lambda m: 'xícaras' if m.group(0).endswith('s') else 'xícara', s, flags=re.I)
    s = re.sub(r'\(cha\)', '(chá)', s, flags=re.I)
    s = re.sub(r'\(châ\)', '(chá)', s, flags=re.I)
    s = re.sub(r'\bfuba\b', 'fubá', s)
    s = re.sub(r'\bFUBA\b', 'FUBÁ', s)
    s = re.sub(r'\bFUBAI\b', 'FUBÁ', s)
    s = re.sub(r'\bSOJAI\b', 'SOJA I', s)
    s = re.sub(r'\bINTEGRALI\b', 'INTEGRAL I', s)
    s = re.sub(r'\bINTEGRALII\b', 'INTEGRAL II', s)
    s = re.sub(r'\bPAODE\b', 'PÃO DE', s)
    s = re.sub(r'\bPAEZINHOS\b', 'PÃEZINHOS', s)
    s = re.sub(r'\bBASICA\b', 'BÁSICA', s)
    s = re.sub(r'\bFRANCES\b', 'FRANCÊS', s)
    s = re.sub(r'\bCARA\b', 'CARÁ', s)
    s = re.sub(r'\bABOBORA\b', 'ABÓBORA', s)
    s = re.sub(r'\bfelto\b', 'feito', s)
    s = re.sub(r'\bpadarla\b', 'padaria', s)
    s = re.sub(r'\bblogico\b', 'biológico', s)
    s = re.sub(r'\b3colheres\b', '3 colheres', s)
    s = re.sub(r'\b2xicaras\b', '2 xícaras', s)
    s = re.sub(r'\b8e1/2\b', '8 e 1/2', s)
    s = re.sub(r'\s{2,}', ' ', s).strip()
    return s

# Drop obvious OCR orphan noise tokens (like "3 a", "au", "AU", "056", "9200", "oHOlw", "cise DIA")
ORPHAN_RE = re.compile(r'^([:.I|+E\-]+|\d{1,4}\s*[-a-zA-Z]?|[a-zA-Z]{1,2}|oHOlw|cise DIA)$')

def join_clean_lines(lines):
    out = []
    for ln in lines:
        s = clean_text_line(ln)
        if not s or ORPHAN_RE.fullmatch(s):
            continue
        if out and out[-1].endswith("-") and not out[-1].endswith(" -") and len(s) > 0 and s[0].islower():
            out[-1] = out[-1][:-1] + s
        else:
            out.append(s)
    return out

# ==============================================================================
# SMART STRUCTURED RECIPE PARSER:
# - Strict .lbl (ONLY short section headers <= 34 chars!)
# - Merges broken mid-sentence lines in Modo de Fazer / Preparo / Dicas into continuous paragraphs!
# - Groups Rendimento & Valor calórico into .meta-box
# - Groups Dica / Observação / Sugestão into .tip-box (with continuation lines merged!)
# ==============================================================================
SHORT_HEAD_RE = re.compile(
    r'^(ingredientes|modo de fazer|modo de preparo|preparo(?: da soja| do p[aã]o| da massa| do creme| da cobertura| da calda)?|t[eé]cnica de preparo|massa|recheio|cobertura|calda|creme|base|montagem|finaliza[çc][aã]o|glac[eê]|suspiro|molho|para pincelar|demais ingredientes)\s*:?$',
    re.I
)
META_RE = re.compile(r'^(rendimento|valor cal[oó]rico(?:\s+total)?)\s*:?\s*(.*)$', re.I)
TIP_RE = re.compile(r'^(dica(?:\s+de\s+aproveitamento)?|observa[çc][aã]o|obs\.?|sugest[aã]o|nota)\s*:?\s*(.*)$', re.I)

def parse_structured_blocks(raw_lines):
    """Returns a list of clean typed blocks: ('lbl', text), ('ing', text), ('prep', text), ('tip', label, text), ('meta', label, text)"""
    lines = join_clean_lines(raw_lines)
    blocks = []
    mode = "ing"  # default before seeing Modo de Fazer
    for ln in lines:
        # 1) Short section header -> .lbl (strict <= 34 chars)
        if len(ln) <= 34 and SHORT_HEAD_RE.match(ln):
            lbl = ln.rstrip(":")
            blocks.append(("lbl", lbl))
            if re.match(r'^(modo|preparo|t[eé]cnica|montagem|finaliza)', lbl, re.I):
                mode = "prep"
            else:
                mode = "ing"
            continue

        # 2) Rendimento / Valor calórico -> .meta-box
        mm = META_RE.match(ln)
        if mm:
            blocks.append(("meta", mm.group(1).strip().capitalize(), mm.group(2).strip()))
            mode = "meta"
            continue

        # 3) Dica / Observação / Sugestão -> .tip-box
        tm = TIP_RE.match(ln)
        if tm:
            blocks.append(("tip", tm.group(1).strip().rstrip(".").capitalize(), tm.group(2).strip()))
            mode = "tip"
            continue

        # 4) Continuation merging depending on current mode!
        if mode == "tip" and blocks and blocks[-1][0] == "tip":
            lbl_t, prev_t = blocks[-1][1], blocks[-1][2]
            blocks[-1] = ("tip", lbl_t, (prev_t + " " + ln).strip())
            continue

        if mode == "meta" and blocks and blocks[-1][0] == "meta":
            lbl_m, prev_m = blocks[-1][1], blocks[-1][2]
            blocks[-1] = ("meta", lbl_m, (prev_m + " " + ln).strip())
            continue

        if mode == "prep":
            is_new_step = bool(re.match(r'^(\d+\s*[.)\-]|[•\-–]\s+)', ln))
            if not is_new_step and blocks and blocks[-1][0] == "prep":
                prev = blocks[-1][1]
                # Merge continuation line into previous step/paragraph unless previous clearly ended a standalone paragraph
                starts_cont = bool(re.match(r'^[a-záéíóúâêôãõç(,;]', ln))
                prev_unfinished = not prev.endswith((".", "!", "?", ":"))
                if starts_cont or prev_unfinished or len(prev) < 95:
                    blocks[-1] = ("prep", prev + " " + ln)
                    continue
            blocks.append(("prep", ln))
            continue

        # mode == "ing": merge obvious wrapped continuation lines (e.g. starts with "(chá)" or lowercase without leading digit)
        if blocks and blocks[-1][0] == "ing":
            starts_qty = bool(re.match(r'^(\d|1/|½|¼|¾|um |uma |meio |meia |sal\b|pimenta|cheiro|erva|queijo|farinha|leite|óleo|margarina|manteiga|açúcar|canela|baunilha|gelo|raspas|suco|casca|caldo|polvilho|fermento)', ln, re.I))
            if (not starts_qty) and (ln.startswith("(") or ln[0].islower()) and len(blocks[-1][1]) < 95:
                blocks[-1] = ("ing", blocks[-1][1] + " " + ln)
                continue
        blocks.append(("ing", ln))

    return blocks

def _clean_blks(blocks):
    out = []
    for b in blocks:
        if b[0] in ("lbl", "ing", "prep"): out.append((b[0], clean_pt_ocr(b[1])))
        elif b[0] in ("tip", "meta"): out.append((b[0], clean_pt_ocr(b[1]), clean_pt_ocr(b[2])))
        else: out.append(b)
    return out

def render_blocks_html(blocks):
    blocks = _clean_blks(blocks)
    parts = []
    meta_buf = []
    def flush_meta():
        if meta_buf:
            rows = "".join(f'<div><strong>{esc(k)}:</strong> {esc(v)}</div>' for k, v in meta_buf)
            parts.append(f'<div class="meta-box">{rows}</div>')
            meta_buf.clear()

    i = 0
    while i < len(blocks):
        b = blocks[i]
        kind = b[0]
        if kind == "meta":
            meta_buf.append((b[1], b[2]))
            i += 1
            continue
        flush_meta()
        if kind == "lbl":
            cls = "lbl lbl-prep" if re.match(r'^(modo|preparo|t[eé]cnica|montagem|finaliza)', b[1], re.I) else "lbl lbl-ing"
            parts.append(f'<div class="{cls}">{esc(b[1])}</div>')
        elif kind == "ing":
            # Group consecutive ing items
            ings = []
            while i < len(blocks) and blocks[i][0] == "ing":
                ings.append(f'<div class="item ing">{esc(blocks[i][1])}</div>')
                i += 1
            parts.append(f'<div class="exp-ing-list">{"".join(ings)}</div>')
            continue
        elif kind == "prep":
            preps = []
            while i < len(blocks) and blocks[i][0] == "prep":
                preps.append(f'<p class="para prep">{esc(blocks[i][1])}</p>')
                i += 1
            parts.append(f'<div class="exp-prep-body">{"".join(preps)}</div>')
            continue
        elif kind == "tip":
            parts.append(f'<div class="tip-box"><strong>{esc(b[1])}:</strong> {esc(b[2])}</div>')
        i += 1
    flush_meta()
    return "".join(parts)

def block_weight(b):
    """Estimated vertical px height of one block on an A5 page (usable body ~575px)."""
    kind = b[0]
    if kind == "lbl": return 26
    if kind == "ing": return 19 + 14 * (len(b[1]) // 56)
    if kind == "prep": return 18 + 15 * ((len(b[1]) + 54) // 58)
    if kind == "tip": return 24 + 14 * ((len(b[2]) + 50) // 55)
    if kind == "meta": return 20 + 13 * (len(b[2]) // 55)
    return 20

_LAST_PACK_DENS = {}

def split_blocks_to_pages(blocks, max_px=520, theme="theme-forest", title="Receita", wc_src="./assets/illus-wc/pao_forma.jpg"):
    """REAL CHROMIUM-MEASURED PACKER:
       1) Always tries 1 single page first across ["", "exp-dense-md", "exp-dense-sm", "exp-dense-xs"].
       2) Only if even exp-dense-xs overflows 1 page, splits into N balanced pages (~55%/45%)
          using sleek .exp-cont-bar and guaranteeing 0 overflow & >= 30% fill on continuations!
    """
    blocks = _clean_blks(blocks)
    if not blocks:
        return [[]]

    def _mk(blks, dens, is_c):
        hd = rhead_wc_html(title, wc_src, is_cont=is_c)
        return (
            f'<div class="pgw exp-page {theme} {dens}" data-p="1"><div class="exp-sheet">'
            f'<div class="exp-runhead"><span>Livro</span><span class="exp-run-cat">Receitas</span></div>'
            f'<article class="exp-recipe">{hd}<div class="exp-rbody">{render_blocks_html(blks)}</div></article>'
            f'<div class="exp-pgn">1</div></div></div>'
        )

    # 1) 1-PAGE-FIRST: try normal -> md -> sm -> xs!
    for dens in ("", "exp-dense-md", "exp-dense-sm", "exp-dense-xs"):
        if _measure(_mk(blocks, dens, False))["ok"]:
            _LAST_PACK_DENS[id(blocks)] = [dens]
            return [blocks]

    # 2) 2-PAGE BALANCED SPLIT (minimize |fill1 - fill2|, keep fill2 >= 30%)
    n = len(blocks)
    if n >= 2:
        for dens in ("exp-dense-md", "exp-dense-sm", "exp-dense-xs"):
            best = None
            for cut in range(1, n):
                if blocks[cut - 1][0] == "lbl": continue
                b1, b2 = blocks[:cut], blocks[cut:]
                m1 = _measure(_mk(b1, dens, False))
                if not m1["ok"]: break
                m2 = _measure(_mk(b2, dens, True))
                if m2["ok"]:
                    pen = 10.0 if m2["fill"] < 0.30 else 0.0
                    sc = abs(m1["fill"] - m2["fill"]) + pen
                    if best is None or sc < best[0]:
                        best = (sc, cut)
            if best is not None:
                cut = best[1]
                ch = [blocks[:cut], blocks[cut:]]
                _LAST_PACK_DENS[id(ch[0])] = dens
                _LAST_PACK_DENS[id(ch[1])] = dens
                return ch

    # 3) 3+ PAGE BALANCED SPLIT (for long technical chapters in Panificação)
    dens = "exp-dense-sm"
    chunks = []
    idx = 0
    while idx < n:
        is_c = len(chunks) > 0
        lo, hi = idx + 1, n
        fit = idx + 1
        while lo <= hi:
            mid = (lo + hi) // 2
            cand = mid
            if cand < n and blocks[cand - 1][0] == "lbl" and cand - 1 > idx:
                cand -= 1
            if _measure(_mk(blocks[idx:cand], dens, is_c))["ok"]:
                fit = cand; lo = mid + 1
            else:
                hi = mid - 1
        if fit <= idx: fit = idx + 1
        # Split giant single paragraph if it alone overflows
        if fit == idx + 1 and not _measure(_mk(blocks[idx:fit], dens, is_c))["ok"]:
            b = blocks[idx]
            if b[0] == "prep" and len(b[1]) > 350:
                txt = b[1]
                sp = txt.rfind(". ", 0, len(txt) // 2 + 100)
                if sp < 80: sp = len(txt) // 2
                blocks = blocks[:idx] + [("prep", txt[:sp+1].strip()), ("prep", txt[sp+1:].strip())] + blocks[idx+1:]
                n = len(blocks)
                continue
        chunks.append(blocks[idx:fit])
        idx = fit

    # Rebalance last 2 chunks so final page never has < 32% fill
    if len(chunks) >= 2:
        m_last = _measure(_mk(chunks[-1], dens, True))
        if m_last["fill"] < 0.32:
            comb = chunks[-2] + chunks[-1]
            ic_prev = len(chunks) > 2
            best = None
            for cut in range(1, len(comb)):
                if comb[cut - 1][0] == "lbl": continue
                m1 = _measure(_mk(comb[:cut], dens, ic_prev))
                if not m1["ok"]: break
                m2 = _measure(_mk(comb[cut:], dens, True))
                if m2["ok"]:
                    sc = abs(m1["fill"] - m2["fill"])
                    if best is None or sc < best[0]: best = (sc, cut)
            if best:
                cut = best[1]
                chunks[-2], chunks[-1] = comb[:cut], comb[cut:]

    for c in chunks:
        _LAST_PACK_DENS[id(c)] = dens
    return chunks

def rhead_wc_html(title, wc_src, author="", num_badge="", is_cont=False):
    title = clean_pt_ocr(title)
    if is_cont:
        return f'<div class="exp-cont-bar"><span class="cont-title">{esc(title)}</span><span class="cont-tag">continuação</span></div>'
    num_h = f'<span class="rnum">{esc(num_badge)}</span> ' if num_badge else ""
    auth_h = f'<div class="exp-author">— {esc(clean_pt_ocr(author))}</div>' if author else ""
    return f"""<div class="rhead rhead-wc">
        <img class="wc-thumb" src="{wc_src}" alt="" loading="lazy">
        <div class="rhead-txt"><h2 class="rtitle">{num_h}{esc(title)}</h2>{auth_h}</div>
      </div>"""

def wm_wc_html(wc_src):
    return f'<div class="exp-wm-wrap"><img class="wc-wm" src="{wc_src}" alt="" aria-hidden="true" loading="lazy"></div>'

def make_cover(theme, kicker, title_html, subtitle, meta, edition, illus_html=""):
    return f"""<div class="pgw exp-page exp-cover-page theme-{theme}" data-p="1">
  <div class="exp-cover"><div class="exp-cover-outer"><div class="exp-cover-inner">
    <div class="exp-cover-top">COLEÇÃO DE FAMÍLIA</div>
    <div class="exp-cover-orn">❦</div>
    <div class="exp-cover-title-wrap">
      <div class="exp-cover-kicker">{esc(kicker)}</div>
      <h1 class="exp-cover-title">{title_html}</h1>
      <div class="exp-cover-rule"></div>
      <div class="exp-cover-sub">{esc(subtitle)}</div>
    </div>
    {illus_html}
    <div class="exp-cover-foot">
      <div class="exp-cover-meta">{esc(meta)}</div>
      <div class="exp-cover-ed">{esc(edition)}</div>
    </div>
  </div></div></div>
</div>"""

def make_toc_pages(theme, book_run, section_title, items, start_pg, per_page=20, extra_note=""):
    out = []
    chunks = [items[i:i+per_page] for i in range(0, len(items), per_page)] or [[]]
    for ci, chunk in enumerate(chunks):
        pg = start_pg + ci
        sub = f"Parte {ci+1} de {len(chunks)}" if len(chunks) > 1 else ""
        lis = []
        for it in chunk:
            who = f' <span class="who">({esc(it["author"])})</span>' if it.get("author") else ""
            lis.append(f'<li><a href="#p-{it["page"]}" data-goto-page="{it["page"]}"><span class="iname">{esc(it["title"])}{who}</span><span class="dots"></span><span class="ipg">{it["page"]}</span></a></li>')
        note_h = f'<div class="exp-toc-note">{esc(extra_note)}</div>' if (extra_note and ci == len(chunks)-1) else ""
        h = f"""<div class="pgw exp-page exp-toc-page theme-{theme}" data-p="{pg}"><div class="exp-sheet"><div class="exp-toc-head"><div class="exp-book-run">{esc(book_run)}</div><div class="ornament"><span>❦</span></div><h2 class="indextitle">{esc(section_title)}</h2>{f'<div class="exp-toc-sub">{esc(sub)}</div>' if sub else ''}</div><ol class="exp-toc-list">{''.join(lis)}</ol>{note_h}<div class="exp-pgn">{pg}</div></div></div>"""
        out.append({"page": pg, "html": h, "text": section_title + " " + " ".join(x["title"] + " " + x.get("author","") for x in chunk)})
    return out

def make_divider(theme, pg, kicker, title, count_label, wc_src):
    h = f"""<div class="pgw exp-page exp-divider-page theme-{theme}" data-p="{pg}"><div class="exp-sheet exp-divider-sheet"><div class="exp-div-inner"><div class="exp-div-kicker">{esc(kicker)}</div><img class="wc-div-medallion" src="{wc_src}" alt="" loading="lazy"><h2 class="exp-div-title">{esc(title)}</h2><div class="exp-div-rule"></div><div class="exp-div-count">{esc(count_label)}</div></div><div class="exp-pgn">{pg}</div></div></div>"""
    return {"page": pg, "html": h, "text": f"{kicker} {title} {count_label}"}


def _autofit_pages(pages_list):
    """Guarantee EVERY single exp-page in pages_list uses the most comfortable density that fits with 0 overflow!"""
    for p in pages_list:
        h = p["html"]
        if 'exp-sheet' not in h or 'exp-cover-page' in h or 'exp-toc-page' in h or 'exp-div-page' in h or 'exp-poema-page' in h or 'exp-table' in h:
            continue
        # Strip any old density class and pick the loosest density that fits cleanly (overflow <= 0)!
        base = re.sub(r'\bexp-dense-(?:xs|sm|md|lg|xl)\b', '', h)
        chosen = None
        for d in ("", "exp-dense-md", "exp-dense-sm", "exp-dense-xs"):
            cand = base.replace('class="pgw exp-page ', f'class="pgw exp-page {d} ', 1) if d else base
            if _measure(cand)["ok"]:
                chosen = cand
                break
        if chosen is not None:
            p["html"] = chosen

def write_print_html(book_id, title, pages):
    _autofit_pages(pages)
    body = "\n".join(p["html"].replace("./assets/", "../assets/") for p in pages)
    doc = f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>{esc(title)} — Coleção de Família</title><link rel="stylesheet" href="../assets/fonts.css"><link rel="stylesheet" href="../assets/book-shared.css"><style>@page {{ size: A5 portrait; margin: 0; }} html, body {{ margin: 0; padding: 0; background: #fffaf1; }} .pgw.exp-page {{ width: 148mm; height: 210mm; page-break-after: always; break-after: page; overflow: hidden; position: relative; }} .pgw.exp-page:last-child {{ page-break-after: auto; break-after: auto; }}</style></head><body class="print-standalone">{body}</body></html>"""
    with open(f"{REPO}/print/{book_id}.html", "w", encoding="utf-8") as f:
        f.write(doc)

search_index = []

# ==============================================================================
# VOL. I — SALGADOS MOUTA (index only)
# ==============================================================================
with open(f"{REPO}/books/salgados-mouta.json", encoding="utf-8") as f:
    b1 = json.load(f)
b1_ptxt = {p["page"]: p.get("text", "") for p in b1["pages"]}
for sec in b1["tocSections"]:
    for it in sec["items"]:
        ptxt = b1_ptxt.get(it["page"], "")
        search_index.append({"bookId": "salgados-mouta", "volume": "Vol. I", "bookTitle": "Salgados da Família Mouta", "theme": "wine", "title": it["title"], "author": it.get("author", ""), "category": "Salgados", "page": it["page"], "snippet": ptxt[:220], "search": norm_s(f"{it['title']} {it.get('author','')} {ptxt}")})

# ==============================================================================
# VOL. II — RECEITAS EXPERIMENTADAS (Tighten p10 density so 0 overflow!)
# ==============================================================================
with open(f"{REPO}/books/receitas-experimentadas.json", encoding="utf-8") as f:
    b2 = json.load(f)
for p in b2["pages"]:
    if p["page"] == 10:
        p["html"] = p["html"].replace("exp-dense-lg", "exp-dense-xl").replace("exp-dense-md", "exp-dense-xl")
with open(f"{REPO}/books/receitas-experimentadas.json", "w", encoding="utf-8") as f:
    json.dump(b2, f, ensure_ascii=False)
write_print_html("receitas-experimentadas", "Receitas Experimentadas", b2["pages"])
b2_ptxt = {p["page"]: p.get("text", "") for p in b2["pages"]}
for sec in b2["tocSections"]:
    for it in sec["items"]:
        ptxt = b2_ptxt.get(it["page"], "")
        search_index.append({"bookId": "receitas-experimentadas", "volume": "Vol. II", "bookTitle": "Receitas Experimentadas", "theme": "olive", "title": it["title"], "author": it.get("author", ""), "category": sec["label"], "page": it["page"], "snippet": ptxt[:220], "search": norm_s(f"{it['title']} {it.get('author','')} {ptxt}")})
print("Vol. II updated (p10 tightened)")

# ==============================================================================
# VOL. III — LIVRO DE DOCES (Enforce strict <= 34 char .lbl + auto-split long recipes!)
# ==============================================================================
with open("/workspace/livros-receitas-novos/a/livro_de_doces.json", encoding="utf-8") as f:
    rec_a = json.load(f)["recipes"]

# Convert each recipe's sections into strict blocks (splitting any label > 34 chars into short .lbl + .tip-box!)
rec_a_blocks = []
for r in rec_a:
    blks = []
    for s in r["sections"]:
        lbl = (s.get("label") or ("Ingredientes" if s["type"] == "ingredients" else "Modo de preparo")).strip()
        note = ""
        if len(lbl) > 34:
            m = re.match(r'^([^(]+?)\s*\((.+)\)$', lbl)
            if m:
                lbl, note = m.group(1).strip(), m.group(2).strip()
            else:
                lbl, note = lbl[:30].rsplit(" ", 1)[0], lbl
        blks.append(("lbl", lbl))
        if note:
            blks.append(("tip", "Nota", note))
        if s["type"] == "ingredients":
            for it in s.get("items", []):
                blks.append(("ing", it))
        else:
            for p_txt in s.get("paragraphs", []):
                blks.append(("prep", p_txt))
    rec_a_blocks.append((r, split_blocks_to_pages(blks, max_px=535)))

toc_cnt_a = (len(rec_a) + 19) // 20
cur_pg_a = 1 + toc_cnt_a + 2
toc_a = []
rec_pages_a = []
for i, (r, page_chunks) in enumerate(rec_a_blocks):
    first_pg = cur_pg_a
    author = (r.get("author") or "").strip()
    toc_a.append({"id": f"doce-{i+1}", "title": r["title"], "author": author, "page": first_pg, "category": "Doces"})
    wc = pick_wc(r["title"], "doces", i)
    for ci, blks in enumerate(page_chunks):
        pg = cur_pg_a; cur_pg_a += 1
        h_est = sum(block_weight(b) for b in blks)
        dens = "exp-dense-xl" if h_est > 470 else ("exp-dense-lg" if h_est > 390 else ("exp-dense-md" if h_est > 280 else "exp-dense-sm"))
        wm = wm_wc_html(wc) if h_est < 320 else ""
        h = f"""<div class="pgw exp-page theme-rose {dens}" data-p="{pg}" id="doce-{i+1}{'-c'+str(ci) if ci else ''}"><div class="exp-sheet"><div class="exp-runhead"><span>Livro de Doces</span><span class="exp-run-cat">Doces</span></div><article class="exp-recipe">{rhead_wc_html(r["title"], wc, author if ci==0 else "", "", ci>0)}<div class="exp-rbody">{render_blocks_html(blks)}</div></article>{wm}<div class="exp-pgn">{pg}</div></div></div>"""
        txt = f"{r['title']} {author} " + " ".join(b[-1] for b in blks)
        rec_pages_a.append({"page": pg, "html": h, "text": txt})
    full_txt = f"{r['title']} {author} " + " ".join(b[-1] for ch in page_chunks for b in ch)
    search_index.append({"bookId": "doces-mouta", "volume": "Vol. III", "bookTitle": "Livro de Doces", "theme": "rose", "title": r["title"], "author": author, "category": "Doces", "page": first_pg, "snippet": full_txt[:220], "search": norm_s(full_txt)})

pages_a = [{"page": 1, "html": make_cover("rose", "CADERNO MANUSCRITO", "Livro de<br><em>Doces</em>", "Bolos · Tortas · Pavês · Biscoitos · Sobremesas", f"{len(rec_a)} Receitas Transcritas do Original", "“Life is sweet” · Família Mouta", illus_html='<div class="exp-cover-emblem"><img class="cov-wc-emblem" src="./assets/illus-wc/bolo_choc.jpg" alt=""></div>'), "text": "Livro de Doces Life is sweet Família Mouta"}]
pages_a.extend(make_toc_pages("rose", "Livro de Doces", "ÍNDICE — DOCES", toc_a, 2, per_page=20))
pages_a.append(make_divider("rose", 2 + toc_cnt_a, "CADERNO DE RECEITAS", "Doces & Sobremesas", f"{len(rec_a)} receitas manuscritas", "./assets/illus-wc/pudim.jpg"))
pages_a.extend(rec_pages_a)

_autofit_pages(pages_a)
book_a = {"id": "doces-mouta", "title": "Livro de Doces", "subtitle": "Caderno Manuscrito · “Life is sweet”", "theme": "rose", "pageCount": len(pages_a), "recipeCount": len(rec_a), "tocSections": [{"label": f"Receitas Doces ({len(rec_a)})", "items": toc_a}], "pages": pages_a}
with open(f"{REPO}/books/doces-mouta.json", "w", encoding="utf-8") as f:
    json.dump(book_a, f, ensure_ascii=False)
write_print_html("doces-mouta", "Livro de Doces", pages_a)
print(f"Vol. III doces-mouta rebuilt: {len(pages_a)} pages, {len(rec_a)} recipes")

# ==============================================================================
# VOL. IV — CLUBE DAS ACÁCIAS (Smart packing by pixel height + multi-page Dicas -> 0 overflow!)
# ==============================================================================
with open("/workspace/livros-receitas-novos/b/front_matter.json", encoding="utf-8") as f:
    fm_b = json.load(f)
with open("/workspace/livros-receitas-novos/b/clube_das_acacias.json", encoding="utf-8") as f:
    src_b = json.load(f)
rec_b = src_b["recipes"]
dicas_b = join_clean_lines(src_b["dicas"])

pages_b = [{"page": 1, "html": make_cover("navy", "LOJA MAÇÔNICA CASTRO ALVES II, Nº 273", "Clube das<br><em>Acácias</em>", "Fernandópolis · 327 Receitas Selecionadas", "3ª Edição · 1991 · Com Agradecimento e Medidas", "Dedicatória: Para Aline, com carinho — Angela (17-06-91)", illus_html='<div class="exp-cover-emblem"><img class="cov-wc-emblem" src="./assets/illus-wc/batida_morango.jpg" alt=""></div>'), "text": "Clube das Acácias Loja Maçônica Castro Alves II 273 Fernandópolis 327 Receitas"}]
ag = fm_b["agradecimento"]
pages_b.append({"page": 2, "html": f"""<div class="pgw exp-page theme-navy exp-dense-md" data-p="2"><div class="exp-sheet"><div class="exp-runhead"><span>Clube das Acácias</span><span class="exp-run-cat">Agradecimento</span></div>{rhead_wc_html(ag["titulo"], "./assets/illus-wc/cesta_ervas.jpg", "Loja Maçônica Castro Alves II, nº 273 — Fernandópolis")}<div class="exp-prep-body">{''.join(f'<p class="para prep">{esc(p)}</p>' for p in ag["paragrafos"])}</div><div class="exp-sig-box">{'<br>'.join(esc(x) for x in ag["assinatura"])}</div><div class="exp-dedic-box"><span class="exp-dedic-lbl">Dedicatória manuscrita no exemplar:</span><br><em>“{esc(ag["dedicatoria"])}”</em></div><div class="lbl lbl-ing">Tiragens</div><div class="exp-ing-list">{''.join(f'<div class="item ing">{esc(t)}</div>' for t in ag["tiragens"])}</div><div class="exp-pgn">2</div></div></div>""", "text": ag["titulo"] + " " + " ".join(ag["paragrafos"]) + " " + ag["dedicatoria"] + " " + " ".join(ag["tiragens"])})
med = fm_b["medidas"]
sol_rows = "".join(f'<tr><td><strong>{esc(x["item"])}</strong></td><td>{esc(x["peso"])}</td><td>{esc(x["xicaras"])}</td><td>{esc(x["colheres"])}</td></tr>' for x in med["solidos"])
liq_rows = "".join(f'<tr><td>{esc(x["item"])}</td><td><strong>{esc(x["equiv"])}</strong></td></tr>' for x in med["liquidos"])
pages_b.append({"page": 3, "html": f"""<div class="pgw exp-page theme-navy exp-dense-sm" data-p="3"><div class="exp-sheet"><div class="exp-runhead"><span>Clube das Acácias</span><span class="exp-run-cat">Medidas</span></div>{rhead_wc_html(med["titulo"], "./assets/illus-wc/medidas.jpg")}<div class="lbl lbl-ing">Sólidos</div><table class="exp-table"><thead><tr><th>Ingrediente</th><th>Peso</th><th>Equiv. Xícaras</th><th>Equiv. Colheres</th></tr></thead><tbody>{sol_rows}</tbody></table><div class="lbl lbl-prep" style="margin-top:12px">Líquidos</div><table class="exp-table"><tbody>{liq_rows}</tbody></table>{wm_wc_html("./assets/illus-wc/balanca.jpg")}<div class="exp-pgn">3</div></div></div>""", "text": med["titulo"] + " sólidos líquidos açúcar farinha manteiga leite"})
pages_b.append(None) # Page 4 TOC

cur_pg_b = 5
cat_starts = []
toc_sections_b = []
for ci, c in enumerate(fm_b["categories"]):
    cat_name = c["name"]
    items = [r for r in rec_b if c["start"] <= r["num"] <= c["end"]]
    cat_starts.append((cat_name, len(items), cur_pg_b))
    pages_b.append(make_divider("navy", cur_pg_b, "CATEGORIA", cat_name.title(), f"{len(items)} receitas", pick_wc(cat_name, cat_name, ci)))
    cur_pg_b += 1
    toc_cat = []
    # Pre-parse each recipe into clean blocks + height estimate
    parsed_items = []
    for r in items:
        tc = clean_text_line(r["title"])
        blks = parse_structured_blocks(r["lines"])
        h_est = 62 + sum(block_weight(b) for b in blks)
        parsed_items.append((r["num"], tc, blks, h_est))

    idx = 0
    while idx < len(parsed_items):
        num1, t1, blks1, h1 = parsed_items[idx]
        idx += 1
        # If single recipe is huge (>520px), split it across 2 pages cleanly!
        if h1 > 520:
            chunks = split_blocks_to_pages(blks1, max_px=490)
            first_pg = cur_pg_b
            wc = pick_wc(t1, cat_name, num1)
            toc_cat.append({"id": f"acacia-{num1}", "title": f"{num1:02d} — {t1}", "author": "", "page": first_pg, "category": cat_name})
            for k_i, ch in enumerate(chunks):
                pg = cur_pg_b; cur_pg_b += 1
                pages_b.append({"page": pg, "html": f"""<div class="pgw exp-page theme-navy exp-dense-lg" data-p="{pg}"><div class="exp-sheet"><div class="exp-runhead"><span>Clube das Acácias</span><span class="exp-run-cat">{esc(cat_name.title())}</span></div><article class="exp-recipe">{rhead_wc_html(t1, wc, "", f"{num1:02d}", k_i>0)}<div class="exp-rbody">{render_blocks_html(ch)}</div></article><div class="exp-pgn">{pg}</div></div></div>""", "text": f"{num1:02d} {t1} " + " ".join(b[-1] for b in ch)})
            rt = f"{num1:02d} {t1} " + " ".join(b[-1] for b in blks1)
            search_index.append({"bookId": "clube-das-acacias", "volume": "Vol. IV", "bookTitle": "Clube das Acácias", "theme": "navy", "title": f"{num1:02d} — {t1}", "author": "", "category": cat_name.title(), "page": first_pg, "snippet": rt[:220], "search": norm_s(rt)})
            continue

        batch = [(num1, t1, blks1, h1)]
        if idx < len(parsed_items) and (h1 + parsed_items[idx][3] <= 510):
            batch.append(parsed_items[idx])
            idx += 1

        pg = cur_pg_b; cur_pg_b += 1
        cards_h, pg_txt = [], []
        for num_r, t_r, blks_r, _ in batch:
            wc = pick_wc(t_r, cat_name, num_r)
            toc_cat.append({"id": f"acacia-{num_r}", "title": f"{num_r:02d} — {t_r}", "author": "", "page": pg, "category": cat_name})
            cards_h.append(f'<article class="exp-recipe exp-compact-rec" id="acacia-{num_r}">' + rhead_wc_html(t_r, wc, "", f"{num_r:02d}") + f'<div class="exp-rbody">{render_blocks_html(blks_r)}</div></article>')
            rt = f"{num_r:02d} {t_r} " + " ".join(b[-1] for b in blks_r)
            pg_txt.append(rt)
            search_index.append({"bookId": "clube-das-acacias", "volume": "Vol. IV", "bookTitle": "Clube das Acácias", "theme": "navy", "title": f"{num_r:02d} — {t_r}", "author": "", "category": cat_name.title(), "page": pg, "snippet": rt[:220], "search": norm_s(rt)})
        tot_h = sum(x[3] for x in batch)
        dens = "exp-dense-xl" if tot_h > 440 else ("exp-dense-lg" if tot_h > 350 else "exp-dense-md")
        pages_b.append({"page": pg, "html": f"""<div class="pgw exp-page theme-navy {dens}" data-p="{pg}"><div class="exp-sheet"><div class="exp-runhead"><span>Clube das Acácias</span><span class="exp-run-cat">{esc(cat_name.title())}</span></div><div class="exp-multi-wrap">{''.join(cards_h)}</div><div class="exp-pgn">{pg}</div></div></div>""", "text": " ".join(pg_txt)})
    toc_sections_b.append({"label": f"{cat_name.title()} ({len(items)})", "items": toc_cat})

# Split Dicas across 2 clean pages so it NEVER overflows!
dicas_pg_b = cur_pg_b
dicas_blks = [("prep", ln) for ln in dicas_b]
for di, dch in enumerate(split_blocks_to_pages(dicas_blks, max_px=490)):
    pg = cur_pg_b; cur_pg_b += 1
    pages_b.append({"page": pg, "html": f"""<div class="pgw exp-page theme-navy exp-dense-md" data-p="{pg}"><div class="exp-sheet"><div class="exp-runhead"><span>Clube das Acácias</span><span class="exp-run-cat">Dicas</span></div>{rhead_wc_html("Dicas Culinárias", "./assets/illus-wc/cesta_ervas.jpg", "", "", di>0)}{render_blocks_html(dch)}<div class="exp-pgn">{pg}</div></div></div>""", "text": "Dicas Culinárias " + " ".join(b[1] for b in dch)})

toc_sections_b.insert(0, {"label": "Abertura e Referência", "items": [
    {"id": "acacia-agrad", "title": "Agradecimento, Dedicatória e Tiragens", "author": "Titosi / Hideko · Angela", "page": 2},
    {"id": "acacia-med", "title": "Medidas de Pesos Equivalentes", "author": "", "page": 3},
    {"id": "acacia-dicas", "title": "Dicas Culinárias", "author": "", "page": dicas_pg_b},
]})
cat_lis = "".join(f'<li><a href="#p-{sp}" data-goto-page="{sp}"><span class="iname">{esc(cn.title())} <span class="who">({cnt} receitas)</span></span><span class="dots"></span><span class="ipg">{sp}</span></a></li>' for cn, cnt, sp in cat_starts) + f'<li class="exp-toc-extra"><a href="#p-{dicas_pg_b}" data-goto-page="{dicas_pg_b}"><span class="iname">Dicas Culinárias</span><span class="dots"></span><span class="ipg">{dicas_pg_b}</span></a></li>'
pages_b[3] = {"page": 4, "html": f"""<div class="pgw exp-page exp-toc-page theme-navy" data-p="4"><div class="exp-sheet"><div class="exp-toc-head"><div class="exp-book-run">Clube das Acácias · Fernandópolis</div><div class="ornament"><span>❦</span></div><h2 class="indextitle">ÍNDICE GERAL</h2><div class="exp-toc-sub">11 categorias · 327 receitas</div></div><ol class="exp-toc-list">{cat_lis}</ol><div class="exp-pgn">4</div></div></div>""", "text": "Índice Geral " + " ".join(cn for cn, _, _ in cat_starts)}

_autofit_pages(pages_b)
book_b = {"id": "clube-das-acacias", "title": "Clube das Acácias", "subtitle": "Loja Maçônica Castro Alves II, nº 273 — Fernandópolis", "theme": "navy", "pageCount": len(pages_b), "recipeCount": len(rec_b), "tocSections": toc_sections_b, "pages": pages_b}
with open(f"{REPO}/books/clube-das-acacias.json", "w", encoding="utf-8") as f:
    json.dump(book_b, f, ensure_ascii=False)
write_print_html("clube-das-acacias", "Clube das Acácias — Fernandópolis", pages_b)
print(f"Vol. IV clube-das-acacias rebuilt: {len(pages_b)} pages, {len(rec_b)} recipes")

# ==============================================================================
# VOL. V — PANIFICAÇÃO ARTESANAL (Merge broken OCR lines + auto-paginate so 0/33 overflow!)
# ==============================================================================
with open("/workspace/livros-receitas-novos/c/ocr_raw.json", encoding="utf-8") as f:
    raw_c = json.load(f)

pages_c = [
    {"page": 1, "html": make_cover("terracotta", "MANUAL TÉCNICO & RECEITUÁRIO", "Panificação<br><em>Artesanal</em>", "Técnicas · Fermentação · Receitas de Pães & Massas", "ITAL / CATI · Exemplar de Cleusa Maria dos Santos Mouta", "Com anotações manuscritas e Figura 1 — Grão de Trigo", illus_html='<div class="exp-cover-emblem"><img class="cov-wc-emblem" src="./assets/illus-wc/pao_artesanal.jpg" alt=""></div>'), "text": "Panificação Artesanal ITAL CATI Cleusa Maria dos Santos Mouta"},
    {"page": 2, "html": f"""<div class="pgw exp-page theme-terracotta exp-dense-sm" data-p="2"><div class="exp-sheet"><div class="exp-runhead"><span>Panificação Artesanal</span><span class="exp-run-cat">Abertura</span></div>{rhead_wc_html("Anotações & Agradecimentos", "./assets/illus-wc/trigo.jpg", "Exemplar de Cleusa Maria dos Santos Mouta")}<div class="exp-dedic-box"><span class="exp-dedic-lbl">Anotação manuscrita na folha de rosto:</span><br><strong>Cleusa Maria dos Santos Mouta</strong><br><br><em>“Para assar pão:<br>20 minutos — temp. 150°<br>180° a 190° → até dourar”</em></div><div class="lbl lbl-prep" style="margin-top:14px">AGRADECIMENTOS</div><div class="exp-prep-body"><p class="para prep">Agradecemos ao Pesquisador Científico Policarpo Vitti do Instituto de Tecnologia de Alimentos — ITAL pelo curso ministrado aos técnicos da rede da CATI e à produtora rural Guiomar Vitti pelo fornecimento de receitas e formulações de pães caseiros.</p></div>{wm_wc_html("./assets/illus-wc/pao_artesanal.jpg")}<div class="exp-pgn">2</div></div></div>""", "text": "Cleusa Maria dos Santos Mouta Para assar pão 20 minutos 150 180 190 dourar Agradecimentos Policarpo Vitti ITAL CATI Guiomar Vitti"}
]

toc_c_tech = [{"id": "pan-abert", "title": "Anotações Manuscritas & Agradecimentos", "author": "Cleusa Maria dos Santos Mouta", "page": 2}]
toc_c_rec = []
cur_pg_c = 3
for p in raw_c:
    pn = p["pdfPage"]
    if pn == 1: continue
    for h in p["halves"]:
        lines = [ln for ln in join_clean_lines(h["lines"]) if "https/" not in ln.lower() and "http" not in ln.lower()]
        if not lines: continue
        title = lines[0]
        for ln in lines[:4]:
            if re.match(r'^(\d+\.|Sumário|Sumario|P[AÃ]O|P[AÃ]ES|P[AÃ]EZINHOS|MASSA|PANETONE|ROSCA|CROISSANT|ANTEPASTO|Imprimir|REFER)', ln, re.I):
                title = ln; break
        if pn == 4: title = "3. O Trigo — Figura 1 (Grão de Trigo)"
        elif pn == 2: title = "Sumário Original"
        elif "imprimir" in title.lower(): title = "Pão Sírio (Almanaque Culinário)"
        is_rec = (pn >= 12) and not title.lower().startswith("refer")
        cat_lbl = "Receitas" if is_rec else "Manual Técnico"
        wc = pick_wc(title, "paes", cur_pg_c)

        if is_rec:
            blks = parse_structured_blocks(lines)
        else:
            # Merge prose lines cleanly into paragraphs for technical chapters
            blks = []
            for ln in lines:
                if blks and blks[-1][0] == "prep" and not re.match(r'^(\d+\.|[•\-–]|Sumário|Figura)', ln, re.I) and (ln[0].islower() or not blks[-1][1].endswith((".", ":", "!", "?"))):
                    blks[-1] = ("prep", blks[-1][1] + " " + ln)
                else:
                    blks.append(("prep", ln))

        max_h = 370 if pn == 4 else 495 # Leave space for Figura 1 on pdf p04!
        chunks = split_blocks_to_pages(blks, max_px=max_h)
        first_pg = cur_pg_c
        for ci, ch in enumerate(chunks):
            pg = cur_pg_c; cur_pg_c += 1
            fig_html = '<div class="exp-illus-wrap"><img class="exp-illus" src="./assets/illus-books/grao_trigo.png" alt="Figura 1 — Grão de trigo"><div class="exp-fig-cap">Figura 1 — Grão de trigo inteiro e em corte longitudinal (Endosperma, Casca e Germe)</div></div>' if (pn == 4 and ci == len(chunks)-1) else ""
            h_est = sum(block_weight(b) for b in ch)
            dens = "exp-dense-lg" if h_est > 400 else "exp-dense-md"
            pages_c.append({"page": pg, "html": f"""<div class="pgw exp-page theme-terracotta {dens}" data-p="{pg}"><div class="exp-sheet"><div class="exp-runhead"><span>Panificação Artesanal</span><span class="exp-run-cat">{cat_lbl}</span></div>{rhead_wc_html(title[:62], wc, "", "", ci>0)}<div class="exp-rbody">{render_blocks_html(ch)}</div>{fig_html}<div class="exp-pgn">{pg}</div></div></div>""", "text": title + " " + " ".join(b[-1] for b in ch)})

        entry = {"id": f"pan-p{first_pg}", "title": title[:60], "author": "", "page": first_pg}
        (toc_c_rec if is_rec else toc_c_tech).append(entry)
        full_t = title + " " + " ".join(b[-1] for b in blks)
        search_index.append({"bookId": "panificacao-artesanal", "volume": "Vol. V", "bookTitle": "Panificação Artesanal", "theme": "terracotta", "title": title[:65], "author": "", "category": cat_lbl, "page": first_pg, "snippet": full_t[:220], "search": norm_s(full_t)})

_autofit_pages(pages_c)
book_c = {"id": "panificacao-artesanal", "title": "Panificação Artesanal", "subtitle": "Manual Técnico e Receituário · ITAL / CATI", "theme": "terracotta", "pageCount": len(pages_c), "recipeCount": len(toc_c_rec), "tocSections": [{"label": f"Manual Técnico ({len(toc_c_tech)})", "items": toc_c_tech}, {"label": f"Receitas de Pães e Massas ({len(toc_c_rec)})", "items": toc_c_rec}], "pages": pages_c}
with open(f"{REPO}/books/panificacao-artesanal.json", "w", encoding="utf-8") as f:
    json.dump(book_c, f, ensure_ascii=False)
write_print_html("panificacao-artesanal", "Panificação Artesanal", pages_c)
print(f"Vol. V panificacao-artesanal rebuilt: {len(pages_c)} pages, {len(toc_c_rec)} recipe sections")

# ==============================================================================
# VOL. VI — COZINHART® VOLUME 1 (Smart height packing + multi-page split for long recipes -> 0 overflow!)
# ==============================================================================
with open("/workspace/livros-receitas-novos/d/cozinhart_parsed.json", encoding="utf-8") as f:
    rec_d = json.load(f)["recipes"]
salg_d = [r for r in rec_d if r["section"] == "salgados"]
doce_d = [r for r in rec_d if r["section"] == "doces"]
manu_d = [r for r in rec_d if r["section"] == "manuscritas"]

coz_cover_illus = '<div class="exp-cover-emblem"><img src="./assets/illus-books/cozinhart_cover.png" alt="Ilustração COZINHART" style="max-height:165px;max-width:210px;object-fit:contain;filter:drop-shadow(0 2px 6px rgba(0,0,0,0.35))"></div>'
pages_d = [{"page": 1, "html": make_cover("cinnamon", "GRÁFICA SCHIMIDT · VOLUME 1", "COZINHART<sup>®</sup>", "Salgados · Doces · Bebidas · 3 Receitas Manuscritas", f"{len(rec_d)} Receitas Organizadas (Edição 170 Receitas)", "Fone (0155) 62-1237", illus_html=coz_cover_illus), "text": "COZINHART Volume 1 170 Receitas Gráfica Schimidt Salgados Doces Bebidas"}]

cur_pg_d = 2
toc_d_salg, toc_d_doce, toc_d_manu = [], [], []
def pack_d(sec_lbl, kicker, items, toc_t, div_wc):
    global cur_pg_d
    pages_d.append(make_divider("cinnamon", cur_pg_d, kicker, sec_lbl, f"{len(items)} receitas", div_wc))
    cur_pg_d += 1
    parsed = []
    for r in items:
        tc = clean_text_line(r["title"])
        blks = parse_structured_blocks(r["lines"])
        h_est = 62 + sum(block_weight(b) for b in blks)
        parsed.append((tc, blks, h_est))

    idx = 0
    while idx < len(parsed):
        t1, blks1, h1 = parsed[idx]; idx += 1
        if h1 > 510:
            chunks = split_blocks_to_pages(blks1, max_px=480)
            first_pg = cur_pg_d
            wc = pick_wc(t1, sec_lbl, first_pg)
            toc_t.append({"id": f"coz-{first_pg}", "title": t1, "author": "", "page": first_pg, "category": sec_lbl})
            for k_i, ch in enumerate(chunks):
                pg = cur_pg_d; cur_pg_d += 1
                pages_d.append({"page": pg, "html": f"""<div class="pgw exp-page theme-cinnamon exp-dense-lg" data-p="{pg}"><div class="exp-sheet"><div class="exp-runhead"><span>COZINHART® Vol. 1</span><span class="exp-run-cat">{esc(sec_lbl)}</span></div><article class="exp-recipe">{rhead_wc_html(t1, wc, "", "", k_i>0)}<div class="exp-rbody">{render_blocks_html(ch)}</div></article><div class="exp-pgn">{pg}</div></div></div>""", "text": t1 + " " + " ".join(b[-1] for b in ch)})
            rt = t1 + " " + " ".join(b[-1] for b in blks1)
            search_index.append({"bookId": "cozinhart-vol1", "volume": "Vol. VI", "bookTitle": "COZINHART® Vol. 1", "theme": "cinnamon", "title": t1, "author": "", "category": sec_lbl, "page": first_pg, "snippet": rt[:220], "search": norm_s(rt)})
            continue

        batch = [(t1, blks1, h1)]
        if idx < len(parsed) and (h1 + parsed[idx][2] <= 500):
            batch.append(parsed[idx]); idx += 1
        pg = cur_pg_d; cur_pg_d += 1
        cards_h, pg_txt = [], []
        for bi, (t_r, blks_r, _) in enumerate(batch):
            wc = pick_wc(t_r, sec_lbl, pg + bi)
            toc_t.append({"id": f"coz-{pg}-{bi}", "title": t_r, "author": "", "page": pg, "category": sec_lbl})
            cards_h.append(f'<article class="exp-recipe exp-compact-rec">' + rhead_wc_html(t_r, wc) + f'<div class="exp-rbody">{render_blocks_html(blks_r)}</div></article>')
            rt = t_r + " " + " ".join(b[-1] for b in blks_r)
            pg_txt.append(rt)
            search_index.append({"bookId": "cozinhart-vol1", "volume": "Vol. VI", "bookTitle": "COZINHART® Vol. 1", "theme": "cinnamon", "title": t_r, "author": "", "category": sec_lbl, "page": pg, "snippet": rt[:220], "search": norm_s(rt)})
        tot_h = sum(x[2] for x in batch)
        dens = "exp-dense-xl" if tot_h > 440 else ("exp-dense-lg" if tot_h > 350 else "exp-dense-md")
        pages_d.append({"page": pg, "html": f"""<div class="pgw exp-page theme-cinnamon {dens}" data-p="{pg}"><div class="exp-sheet"><div class="exp-runhead"><span>COZINHART® Vol. 1</span><span class="exp-run-cat">{esc(sec_lbl)}</span></div><div class="exp-multi-wrap">{''.join(cards_h)}</div><div class="exp-pgn">{pg}</div></div></div>""", "text": " ".join(pg_txt)})

pack_d("Salgados", "PRIMEIRA PARTE", salg_d, toc_d_salg, "./assets/illus-wc/frango_assado.jpg")
pack_d("Doces & Bebidas", "SEGUNDA PARTE", doce_d, toc_d_doce, "./assets/illus-wc/torta_morango.jpg")
pack_d("Anotações Manuscritas", "RECEITAS DA FAMÍLIA", manu_d, toc_d_manu, "./assets/illus-wc/pave_mousse.jpg")

_autofit_pages(pages_d)
book_d = {"id": "cozinhart-vol1", "title": "COZINHART® Volume 1", "subtitle": "Salgados, Doces e Bebidas · Gráfica Schimidt", "theme": "cinnamon", "pageCount": len(pages_d), "recipeCount": len(rec_d), "tocSections": [{"label": f"Salgados ({len(toc_d_salg)})", "items": toc_d_salg}, {"label": f"Doces & Bebidas ({len(toc_d_doce)})", "items": toc_d_doce}, {"label": f"Manuscritas ({len(toc_d_manu)})", "items": toc_d_manu}], "pages": pages_d}
with open(f"{REPO}/books/cozinhart-vol1.json", "w", encoding="utf-8") as f:
    json.dump(book_d, f, ensure_ascii=False)
write_print_html("cozinhart-vol1", "COZINHART® Volume 1", pages_d)
print(f"Vol. VI cozinhart-vol1 rebuilt: {len(pages_d)} pages, {len(rec_d)} recipes")

# ==============================================================================
# VOL. VII — PÃES CASEIROS (Zero big .lbl, clean .meta-box & .tip-box, merged steps, 2-page split for long recipes!)
# ==============================================================================
with open("/workspace/livros-receitas-novos/e/ocr_raw.json", encoding="utf-8") as f:
    raw_e = json.load(f)
e_map = {}
for p in raw_e:
    for h in p["halves"]:
        e_map[(p["pdfPage"], h["side"])] = join_clean_lines(h["lines"])

pages_e = [
    {"page": 1, "html": make_cover("forest", "GOVERNO DO ESTADO DE SÃO PAULO", "Pães<br><em>Caseiros</em>", "Secretaria de Agricultura e Abastecimento · Programa de Orientação ao Consumidor", "38 Receitas (36 Impressas + 2 Manuscritas)", "Novo Tempo — Trabalho e Desenvolvimento", illus_html='<div class="exp-cover-emblem"><img class="cov-wc-emblem" src="./assets/illus-wc/pao_forma.jpg" alt=""></div>'), "text": "Pães Caseiros Governo do Estado de São Paulo Secretaria de Agricultura e Abastecimento Novo Tempo"},
    {"page": 2, "html": f"""<div class="pgw exp-page theme-forest exp-dense-md" data-p="2"><div class="exp-sheet"><div class="exp-runhead"><span>Pães Caseiros</span><span class="exp-run-cat">Créditos &amp; Introdução</span></div>{rhead_wc_html("Introdução & Equipe Técnica", "./assets/illus-wc/trigo.jpg", "Secretaria de Agricultura e Abastecimento · SP")}<div class="exp-prep-body"><p class="para prep">A Secretaria de Agricultura e Abastecimento do Estado de São Paulo, através do Serviço de Orientação ao Consumidor, elaborou este Manual com o objetivo de orientar a população quanto à divulgação de receitas testadas pela Cozinha Experimental. Ao final das receitas você encontrará o rendimento e o valor calórico do pão, de acordo com a Tabela de Composição de Alimentos publicada pela Fundação IBGE.</p><p class="para prep">Uma pessoa adulta, moderadamente ativa, necessita de 3.000 calorias se for homem e 2.200 se for mulher (FAO — Estudios Sobre Nutricion 28, Roma 75), sendo conseguidas através de uma alimentação equilibrada e variada, contendo alimentos de todos os grupos da Roda de Alimentos.</p></div><div class="lbl lbl-ing" style="margin-top:10px">Equipe Técnica</div><div class="exp-ing-list"><div class="item ing"><strong>Economista Doméstica:</strong> Maria Aparecida de Carvalho</div><div class="item ing"><strong>Nutricionistas:</strong> Adriana Pagotto Tasco, Edna Lúcia Volpi e Divarcy Aparecida Silva</div><div class="item ing"><strong>Jornalista:</strong> Paulo dos Santos</div><div class="item ing"><strong>Criação (Publicitária):</strong> Laila Cristina Romanoff</div></div><div class="exp-pgn">2</div></div></div>""", "text": "Introdução Equipe Técnica Maria Aparecida de Carvalho Adriana Pagotto Tasco Edna Lúcia Volpi Divarcy Aparecida Silva Paulo dos Santos Laila Cristina Romanoff"}
]

cur_pg_e = 3
toc_e_front = [{"id": "pc-intro", "title": "Introdução e Equipe Técnica", "author": "Governo de SP", "page": 2}]
for key, title, wc in [
    ((4, "right"), "Roda de Alimentos", "./assets/illus-wc/cesta_ervas.jpg"),
    ((5, "right"), "Pão Caseiro — Orientações Gerais", "./assets/illus-wc/pao_artesanal.jpg"),
    ((6, "left"), "Dicas de Preparo e Conservação", "./assets/illus-wc/medidas.jpg"),
    ((6, "right"), "Pães Caseiros Enriquecidos", "./assets/illus-wc/pao_integral.jpg"),
]:
    lines = [ln for ln in e_map.get(key, []) if not re.fullmatch(r'\d{1,2}', ln)]
    # Merge prose lines into clean paragraphs
    blks = []
    for ln in lines:
        if blks and blks[-1][0] == "prep" and not re.match(r'^(\d+\s*[.\-—]|[•\-–]|DICAS|PROCEDIMENTO|RODA|PAO|PÃO|Grupo)', ln) and (ln[0].islower() or not blks[-1][1].endswith((".", ":", "!", "?"))):
            blks[-1] = ("prep", blks[-1][1] + " " + ln)
        else:
            blks.append(("prep", ln))
    first_pg = cur_pg_e
    for ci, ch in enumerate(split_blocks_to_pages(blks, max_px=490)):
        pg = cur_pg_e; cur_pg_e += 1
        pages_e.append({"page": pg, "html": f"""<div class="pgw exp-page theme-forest exp-dense-md" data-p="{pg}"><div class="exp-sheet"><div class="exp-runhead"><span>Pães Caseiros</span><span class="exp-run-cat">Orientação</span></div>{rhead_wc_html(title, wc, "", "", ci>0)}<div class="exp-rbody">{render_blocks_html(ch)}</div><div class="exp-pgn">{pg}</div></div></div>""", "text": title + " " + " ".join(b[-1] for b in ch)})
    toc_e_front.append({"id": f"pc-f{first_pg}", "title": title, "author": "", "page": first_pg})

# 2 Handwritten recipes
hw_e = [
    ("Pão de forma (Egini)", "Egini", "./assets/illus-wc/pao_forma.jpg", [
        "Ingredientes", "2 copos de leite morno (copo de requeijão)", "2 copos de água (copo de requeijão)", "1 copo de açúcar (copo de requeijão)", "1 copo de óleo (copo de requeijão)", "1 colher (de sopa) de sal (bem cheia)", "4 colheres (de sopa) de fermento Fleischmann", "2 ovos",
        "Modo de fazer", "Colocar tudo no liquidificador. Despejar na bacia, colocar farinha até dar ponto de enrolar. Deixe crescer e sove bem a massa. Repetir isso por 2 ou 3 vezes."
    ]),
    ("Biscoito de vento (Elizete)", "Elizete", "./assets/illus-wc/pao_queijo.jpg", [
        "Ingredientes", "4 copos de polvilho azedo", "2 ovos", "+ de 1/2 copo de óleo", "sal", "leite até ponto de massa mole",
        "Modo de fazer", "Ferver 1 copo de leite com óleo, jogar em cima do polvilho, esfarelar, coloca o ovo, sal e leite. Massa mais mole que para enrolar. Põe no saquinho, forma untada, forno quente."
    ])
]
toc_e_hw = []
for title, author, wc, lines in hw_e:
    pg = cur_pg_e; cur_pg_e += 1
    blks = parse_structured_blocks(lines)
    pages_e.append({"page": pg, "html": f"""<div class="pgw exp-page theme-forest exp-dense-sm" data-p="{pg}"><div class="exp-sheet"><div class="exp-runhead"><span>Pães Caseiros</span><span class="exp-run-cat">Manuscrita</span></div><article class="exp-recipe">{rhead_wc_html(title, wc, f"{author} (manuscrita no exemplar)")}<div class="exp-rbody">{render_blocks_html(blks)}</div></article>{wm_wc_html(wc)}<div class="exp-pgn">{pg}</div></div></div>""", "text": f"{title} {author} " + " ".join(lines)})
    toc_e_hw.append({"id": f"pc-hw{pg}", "title": title, "author": author, "page": pg})
    search_index.append({"bookId": "paes-caseiros", "volume": "Vol. VII", "bookTitle": "Pães Caseiros (SP)", "theme": "forest", "title": title, "author": author, "category": "Manuscritas", "page": pg, "snippet": " ".join(lines)[:220], "search": norm_s(f"{title} {author} " + " ".join(lines))})

MANUAL_E = {
    (13, "left"): ("Broa de Fubá", [
        "Ingredientes", "3 xícaras (chá) de farinha de trigo", "1 xícara (chá) de fubá", "1 xícara (chá) de açúcar", "3 e 1/2 colheres (sopa) de margarina", "1 colher (chá) de sal", "2 e 1/2 colheres (sopa) de fermento em pó", "1 e 1/2 xícara (chá) de água", "1 pitada de erva-doce",
        "Modo de fazer",
        "1. Misture numa vasilha o fermento, 1 colher (sobremesa) de farinha de trigo e 1/2 xícara de água.",
        "2. Numa outra vasilha maior, coloque o restante de farinha de trigo e misture o fermento desmanchado. Junte então a outra parte da água.",
        "3. Coloque o sal, o açúcar, o fubá, a margarina e a erva-doce.",
        "4. Bata bem a massa até que fique macia.",
        "5. Deixe descansar por aproximadamente 40 minutos.",
        "6. Faça os modelos e deixe crescer nas bandejas.",
        "7. Leve ao forno para assar.",
        "Rendimento: 25 broinhas de 35 gramas aproximadamente.",
        "Valor calórico total: 2.724 calorias."
    ]),
    (13, "right"): ("Pãezinhos de Maisena", [
        "Ingredientes", "1 xícara (chá) de maisena", "1 xícara (chá) de farinha de trigo", "1 colher (sopa) de fermento em pó", "1 colher (chá) de sal", "1 colher (sopa) de açúcar", "1 ovo", "2 colheres (sopa) de margarina", "1/2 xícara (chá) de leite",
        "Modo de fazer",
        "1. Peneire a maisena e a farinha de trigo, misture com as pontas dos dedos juntamente com o restante dos ingredientes, até ligar bem a massa.",
        "2. Enrole os pãezinhos.",
        "3. Coloque em forma untada, pincele com gema.",
        "4. Asse em forno quente durante 20 minutos.",
        "Rendimento: 20 pãezinhos.",
        "Valor calórico total: 2.343 calorias."
    ]),
}

toc_e_rec = []
for pn in range(7, 26):
    for side in ("left", "right"):
        if (pn == 25 and side == "right") or (pn == 15 and side == "right"): continue
        if (pn, side) in MANUAL_E:
            rtitle, rlines = MANUAL_E[(pn, side)]
        else:
            raw_l = [ln for ln in e_map.get((pn, side), []) if not re.fullmatch(r'\d{1,2}', ln)]
            if pn == 15 and side == "left":
                raw_l.extend([ln for ln in e_map.get((15, "right"), []) if not re.fullmatch(r'\d{1,2}', ln)])
            if not raw_l: continue
            if pn == 11 and side == "left":
                rtitle = "Pão de Fubá II"
                rlines = [ln for ln in raw_l if "fubá ii" not in ln.lower() and ln != "I"]
            else:
                rtitle = raw_l[0].strip(" -–—:").title()
                for small in (" De ", " Do ", " Da ", " Com ", " E "):
                    rtitle = rtitle.replace(small, small.lower())
                for rom in (" Ii", " Iii", " Iv"):
                    if rtitle.endswith(rom): rtitle = rtitle[:-len(rom)] + rom.upper()
                rlines = raw_l[1:]

        blks = parse_structured_blocks(rlines)
        chunks = split_blocks_to_pages(blks, max_px=510)
        first_pg = cur_pg_e
        wc = pick_wc(rtitle, "paes", first_pg)
        for ci, ch in enumerate(chunks):
            pg = cur_pg_e; cur_pg_e += 1
            h_est = sum(block_weight(b) for b in ch)
            dens = "exp-dense-lg" if h_est > 430 else ("exp-dense-md" if h_est > 320 else "exp-dense-sm")
            wm = wm_wc_html(wc) if h_est < 320 else ""
            pages_e.append({"page": pg, "html": f"""<div class="pgw exp-page theme-forest {dens}" data-p="{pg}"><div class="exp-sheet"><div class="exp-runhead"><span>Pães Caseiros</span><span class="exp-run-cat">Receitas</span></div><article class="exp-recipe">{rhead_wc_html(rtitle, wc, "", "", ci>0)}<div class="exp-rbody">{render_blocks_html(ch)}</div></article>{wm}<div class="exp-pgn">{pg}</div></div></div>""", "text": rtitle + " " + " ".join(b[-1] for b in ch)})
        toc_e_rec.append({"id": f"pc-r{first_pg}", "title": rtitle, "author": "", "page": first_pg})
        full_t = rtitle + " " + " ".join(b[-1] for b in blks)
        search_index.append({"bookId": "paes-caseiros", "volume": "Vol. VII", "bookTitle": "Pães Caseiros (SP)", "theme": "forest", "title": rtitle, "author": "", "category": "Pães Caseiros", "page": first_pg, "snippet": full_t[:220], "search": norm_s(full_t)})

_autofit_pages(pages_e)
book_e = {"id": "paes-caseiros", "title": "Pães Caseiros", "subtitle": "Governo do Estado de São Paulo · Cozinha Experimental", "theme": "forest", "pageCount": len(pages_e), "recipeCount": len(toc_e_rec)+len(toc_e_hw), "tocSections": [{"label": "Introdução, Roda de Alimentos e Dicas", "items": toc_e_front}, {"label": f"Receitas Manuscritas ({len(toc_e_hw)})", "items": toc_e_hw}, {"label": f"Receitas de Pães ({len(toc_e_rec)})", "items": toc_e_rec}], "pages": pages_e}
with open(f"{REPO}/books/paes-caseiros.json", "w", encoding="utf-8") as f:
    json.dump(book_e, f, ensure_ascii=False)
write_print_html("paes-caseiros", "Pães Caseiros — Governo de São Paulo", pages_e)
print(f"Vol. VII paes-caseiros rebuilt: {len(pages_e)} pages, {len(toc_e_rec)+len(toc_e_hw)} recipes")

# Update catalog.json & search-index.json
with open(f"{REPO}/books/catalog.json", encoding="utf-8") as f:
    cat = json.load(f)
counts_map = {
    "salgados-mouta": (b1["pageCount"], 79),
    "receitas-experimentadas": (b2["pageCount"], 77),
    "doces-mouta": (len(pages_a), len(rec_a)),
    "clube-das-acacias": (len(pages_b), len(rec_b)),
    "panificacao-artesanal": (len(pages_c), len(toc_c_rec)),
    "cozinhart-vol1": (len(pages_d), len(rec_d)),
    "paes-caseiros": (len(pages_e), len(toc_e_rec)+len(toc_e_hw)),
}
for b in cat["books"]:
    pc, rc = counts_map[b["id"]]
    b["pageCount"], b["recipeCount"] = pc, rc
    b["printUrl"] = f"./print/{b['id']}.pdf"
with open(f"{REPO}/books/catalog.json", "w", encoding="utf-8") as f:
    json.dump(cat, f, ensure_ascii=False, indent=2)
with open(f"{REPO}/books/search-index.json", "w", encoding="utf-8") as f:
    json.dump(search_index, f, ensure_ascii=False)
print("Updated catalog.json & search-index.json:", len(search_index), "entries")

_browser.close()
_pw.stop()
_httpd.shutdown()
print('=== V8 CHROMIUM REBUILD COMPLETE ===')
