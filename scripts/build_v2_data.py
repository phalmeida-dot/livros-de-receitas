#!/usr/bin/env python3
"""
Build pipeline v2 para Livros de Receitas da Família Mouta.
Lê books/*.json (100% imutáveis), auditoria-receitas/* e cesta-repo/data/precos.json.
Gera data/generated/, mescla com data/reviewed/ (quando existir) e grava data/*.json.
"""
import json, os, re, math, hashlib, unicodedata, statistics, collections
from datetime import date
from bs4 import BeautifulSoup

REPO = "/workspace/livros-de-receitas"
AUDIT = "/workspace/auditoria-receitas"
CESTA_PRECOS = "/workspace/cesta-repo/data/precos.json"
DATA_DIR = os.path.join(REPO, "data")
GEN_DIR = os.path.join(DATA_DIR, "generated")
REV_DIR = os.path.join(DATA_DIR, "reviewed")
REC_DIR = os.path.join(DATA_DIR, "recipes")

for d in (DATA_DIR, GEN_DIR, REV_DIR, REC_DIR):
    os.makedirs(d, exist_ok=True)

BOOKS_META = [
    ("salgados-mouta", "i", "Vol. I", "wine", "#7a1f3d"),
    ("receitas-experimentadas", "ii", "Vol. II", "olive", "#4e6132"),
    ("doces-mouta", "iii", "Vol. III", "rose", "#a33d5c"),
    ("clube-das-acacias", "iv", "Vol. IV", "navy", "#1e3a5f"),
    ("panificacao-artesanal", "v", "Vol. V", "terracotta", "#b04a2b"),
    ("cozinhart-vol1", "vi", "Vol. VI", "cinnamon", "#8c4a1c"),
    ("paes-caseiros", "vii", "Vol. VII", "forest", "#25573c"),
]
BOOK_ORDER = {b[0]: idx for idx, b in enumerate(BOOKS_META)}
BOOK_ROMAN = {b[0]: b[1] for b in BOOKS_META}
BOOK_VOL = {b[0]: b[2] for b in BOOKS_META}
BOOK_COLOR = {b[0]: b[4] for b in BOOKS_META}

def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s)).strip()

def clean_title(t):
    t = (t or "").strip()
    t = re.sub(r"^\s*\d{1,3}\s*[—–\-]\s*", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t

def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-")[:60]

# ------------------------------------------------------------------
# 1. Dicionários: measures.json e allergens.json
# ------------------------------------------------------------------
MEASURES = {
    "units_ml": {
        "xicara": 240, "xicaras": 240, "xic": 240, "xc": 240,
        "copo": 200, "copos": 200, "copo americano": 190, "copo requeijao": 250,
        "colher de sopa": 15, "colheres de sopa": 15, "colher sopa": 15, "colheres sopa": 15, "cs": 15,
        "colher de cha": 5, "colheres de cha": 5, "colher cha": 5, "colheres cha": 5, "cc": 5,
        "colher de sobremesa": 10, "colheres de sobremesa": 10, "colher sobremesa": 10,
        "colher de cafe": 2.5, "colheres de cafe": 2.5, "colher cafe": 2.5,
        "colher": 15, "colheres": 15,
        "litro": 1000, "litros": 1000, "l": 1000,
        "ml": 1, "mililitro": 1, "mililitros": 1,
        "calice": 50, "calices": 50, "prato": 250, "prato fundo": 300,
    },
    "units_g": {
        "kg": 1000, "quilo": 1000, "quilos": 1000, "kilo": 1000, "kilos": 1000,
        "g": 1, "gr": 1, "grs": 1, "grama": 1, "gramas": 1,
        "tablete": 100, "tabletes": 100,
        "pacote": 200, "pacotes": 200, "pct": 200,
        "lata": 395, "latas": 395,
        "caixa": 200, "caixas": 200, "caixinha": 200, "caixinhas": 200,
        "vidro": 200, "vidros": 200, "garrafa": 500, "garrafas": 500,
        "pote": 200, "potes": 200, "sache": 10, "saches": 10, "envelope": 10, "envelopes": 10,
        "dente": 5, "dentes": 5, "cabeca": 40, "maco": 80, "macos": 80,
        "ramo": 10, "ramos": 10, "folha": 2, "folhas": 2,
        "fatia": 30, "fatias": 30, "pedaco": 50, "pedacos": 50,
    },
    "densities_g_per_ml": {
        "farinha de trigo": 0.55, "farinha": 0.55, "fuba": 0.60, "maizena": 0.55, "amido": 0.55,
        "polvilho": 0.58, "aveia": 0.40, "cacau": 0.45, "chocolate em po": 0.50, "nescau": 0.52,
        "achocolatado": 0.52, "acucar": 0.80, "acucar cristal": 0.85, "acucar refinado": 0.78,
        "acucar mascavo": 0.75, "sal": 1.20, "fermento": 0.85, "bicarbonato": 0.90,
        "manteiga": 0.95, "margarina": 0.95, "oleo": 0.92, "azeite": 0.92, "banha": 0.92,
        "leite": 1.03, "agua": 1.00, "creme de leite": 1.01, "leite condensado": 1.30,
        "mel": 1.40, "arroz": 0.85, "feijao": 0.80, "queijo ralado": 0.42, "coco ralado": 0.35,
        "leite em po": 0.50, "leite ninho": 0.50, "requeijao": 1.05, "iogurte": 1.03,
        "vinagre": 1.01, "vinho": 1.00, "suco": 1.04, "molho de tomate": 1.08,
    },
    "unit_weights_g": {
        "ovo": 55, "gema": 20, "clara": 35, "cebola": 110, "tomate": 120, "batata": 150,
        "cenoura": 100, "maca": 150, "banana": 100, "laranja": 160, "limao": 70,
        "pimentao": 120, "abacaxi": 900, "abobrinha": 200, "berinjela": 250,
        "mandioca": 250, "bife": 150, "peito de frango": 400, "frango": 1400,
        "pao": 50, "pao frances": 50, "linguiça": 100, "salsicha": 50,
        "caldo knorr": 10, "tablete caldo": 10, "tablete fermento": 15,
    },
    "container_overrides_g": {
        "leite condensado": {"lata": 395, "caixa": 395, "caixinha": 395},
        "creme de leite": {"lata": 300, "caixa": 200, "caixinha": 200},
        "milho verde": {"lata": 200}, "ervilha": {"lata": 200}, "atum": {"lata": 170},
        "sardinha": {"lata": 125}, "extrato de tomate": {"lata": 140, "sache": 300},
        "molho de tomate": {"lata": 340, "sache": 300}, "leite de coco": {"vidro": 200, "garrafa": 200},
        "azeitona": {"vidro": 150, "sache": 100}, "palmito": {"vidro": 300},
        "manteiga": {"tablete": 200, "pote": 200}, "margarina": {"tablete": 250, "pote": 500},
        "fermento biologico": {"tablete": 15, "sache": 10, "envelope": 10},
        "gelatina": {"pacote": 25, "caixa": 25, "envelope": 12},
        "queijo ralado": {"pacote": 50}, "coco ralado": {"pacote": 100},
        "biscoito": {"pacote": 200}, "bolacha": {"pacote": 200}, "macarrao": {"pacote": 500},
    }
}

ALLERGENS_DEF = {
    "disclaimer": "Lista feita a partir do texto do caderno; confira os rótulos.",
    "contem": [
        {"id": "castanha-do-para", "label": "Castanha-do-pará", "priority": True,
         "patterns": [r"\bcastanha[s]?\s*(?:do|da)?\s*par[aá]\b", r"\bcasta\s*anha\s*do\s*par[aá]\b", r"\bcastanha\s*do\s*brasil\b"]},
        {"id": "outras-castanhas", "label": "Castanhas / oleaginosas", "priority": True,
         "patterns": [r"\bcastanha[s]?\s*de\s*caju\b", r"\bnozes\b", r"\bnoz\b", r"\bamendoa[s]?\b", r"\bavela[s]?\b", r"\bpistache[s]?\b", r"\bmacadamia\b", r"\bpeca[ns]?\b"]},
        {"id": "amendoim", "label": "Amendoim", "priority": True,
         "patterns": [r"\bamendoim\b", r"\bpacoca\b"]},
        {"id": "leite", "label": "Leite / laticínios", "priority": False,
         "patterns": [r"\bleite\b(?!\s+de\s+coco)", r"\bmanteiga\b", r"\bqueijo\b", r"\brequeijao\b", r"\bcreme\s+de\s+leite\b", r"\biogurte\b", r"\bnata\b", r"\bricota\b", r"\bparmesao\b", r"\bmussarela\b", r"\bmozarela\b", r"\bcatupiry\b", r"\bcoalhada\b", r"\bchantilly\b"]},
        {"id": "ovo", "label": "Ovo", "priority": False,
         "patterns": [r"\bovo[s]?\b", r"\bgema[s]?\b", r"\bclara[s]?\b"]},
        {"id": "trigo", "label": "Trigo / glúten", "priority": False,
         "patterns": [r"\bfarinha\s+de\s+trigo\b", r"\btrigo\b", r"\bpao\b", r"\bpaes\b", r"\bmacarrao\b", r"\bfarinha\s+de\s+rosca\b", r"\bmassa\s+folhada\b", r"\baveia\b", r"\bcevada\b", r"\bcenteio\b"]},
        {"id": "peixe-frutos-mar", "label": "Peixe / frutos do mar", "priority": False,
         "patterns": [r"\bbacalhau\b", r"\bcamarao\b", r"\bcamaroes\b", r"\bpeixe\b", r"\batum\b", r"\bsardinha\b", r"\blagosta\b", r"\bsiri\b", r"\bcaranguejo\b", r"\blula\b", r"\bpolvo\b"]},
        {"id": "soja", "label": "Soja", "priority": False,
         "patterns": [r"\bshoyu\b", r"\bmolho\s+de\s+soja\b", r"\bsoja\b", r"\btofu\b"]},
    ],
    "verifique": [
        {"id": "castanha-generica", "label": "Verifique qual castanha", "priority": True,
         "patterns": [r"\bcastanha[s]?\b"]},
    ],
    "industrializado": {
        "id": "industrializado",
        "label": "Industrializado pode conter",
        "patterns": [
            r"\bleite\s+condensado\b", r"\bchocolate\b", r"\bnescau\b", r"\bachocolatado\b", r"\btoddy\b",
            r"\bbiscoito\b", r"\bbolacha\b", r"\bmaizena\b", r"\bmargarina\b", r"\bcaldo\s+knorr\b",
            r"\bcaldo\s+maggi\b", r"\bcreme\s+de\s+cebola\b", r"\bmaionese\b", r"\bketchup\b",
            r"\bmostarda\b", r"\bgelatina\b", r"\bmaria\s+mole\b", r"\bsococo\b", r"\bsazon\b",
            r"\bcatupiry\b", r"\bpresunto\b", r"\bsalsicha\b", r"\blinguica\b", r"\bbacon\b",
        ]
    }
}

# ------------------------------------------------------------------
# 2. Carregar Cesta (precos.json) -> tabela de medianas por ingrediente canônico
# ------------------------------------------------------------------
CANONICAL_INGREDIENTS = [
    # (key, display, keywords_in_recipe, cesta_search_terms, default_unit_kind: 'kg'|'l'|'un', fallback_price_per_kg_or_l)
    ("farinha de trigo", "Farinha de trigo", ["farinha de trigo", "farinha branca"], ["farinha de trigo"], "kg", None),
    ("acucar", "Açúcar", ["acucar refinado", "acucar cristal", "acucar de confeiteiro", "acucar"], ["acucar cristal", "acucar refinado"], "kg", None),
    ("acucar mascavo", "Açúcar mascavo", ["acucar mascavo"], ["acucar mascavo"], "kg", None),
    ("ovo", "Ovo", ["ovo", "ovos", "gema", "gemas", "clara", "claras"], ["ovo branco", "ovo vermelho", "ovos"], "kg", None),
    ("leite", "Leite", ["leite integral", "leite desnatado", "leite morno", "leite frio", "leite quente", "leite"], ["leite uht", "leite integral"], "l", None),
    ("leite condensado", "Leite condensado", ["leite condensado", "leite moca"], ["leite condensado"], "kg", None),
    ("creme de leite", "Creme de leite", ["creme de leite"], ["creme de leite"], "kg", None),
    ("leite de coco", "Leite de coco", ["leite de coco"], ["leite de coco"], "l", None),
    ("leite em po", "Leite em pó", ["leite em po", "leite ninho"], ["leite em po"], "kg", None),
    ("manteiga", "Manteiga", ["manteiga"], ["manteiga"], "kg", None),
    ("margarina", "Margarina", ["margarina", "doriana", "qualy"], ["margarina"], "kg", None),
    ("oleo", "Óleo", ["oleo de soja", "oleo de milho", "oleo de canola", "oleo"], ["oleo de soja", "oleo vegetal"], "l", None),
    ("azeite", "Azeite", ["azeite de oliva", "azeite"], ["azeite de oliva", "azeite extra"], "l", None),
    ("sal", "Sal", ["sal refinado", "sal fino", "sal"], ["sal refinado"], "kg", None),
    ("fermento em po", "Fermento em pó", ["fermento em po", "po royal", "fermento quimico", "fermento"], ["fermento em po", "fermento quimico"], "kg", None),
    ("fermento biologico", "Fermento biológico", ["fermento biologico", "fermento de pao", "fermento fresco", "fermento seco"], ["fermento biologico"], "kg", None),
    ("bicarbonato", "Bicarbonato", ["bicarbonato"], ["bicarbonato de sodio"], "kg", None),
    ("amido de milho", "Amido de milho / Maizena", ["maizena", "maisena", "amido de milho"], ["amido de milho"], "kg", None),
    ("fuba", "Fubá", ["fuba"], ["fuba"], "kg", None),
    ("polvilho", "Polvilho", ["polvilho doce", "polvilho azedo", "polvilho"], ["polvilho"], "kg", None),
    ("aveia", "Aveia", ["aveia"], ["aveia"], "kg", None),
    ("farinha de rosca", "Farinha de rosca", ["farinha de rosca"], ["farinha de rosca"], "kg", None),
    ("farinha de mandioca", "Farinha de mandioca", ["farinha de mandioca", "farinha de mesa"], ["farinha de mandioca"], "kg", None),
    ("chocolate em po", "Chocolate em pó / Achocolatado", ["chocolate em po", "nescau", "achocolatado", "cacau em po", "chocolate do padre", "toddy"], ["achocolatado", "chocolate em po"], "kg", None),
    ("chocolate barra", "Chocolate em barra", ["chocolate meio amargo", "chocolate ao leite", "chocolate branco", "chocolate picado", "chocolate"], ["chocolate barra", "chocolate meio amargo", "chocolate ao leite"], "kg", None),
    ("coco ralado", "Coco ralado", ["coco ralado", "sococo"], ["coco ralado"], "kg", None),
    ("queijo ralado", "Queijo parmesão ralado", ["queijo ralado", "queijo parmesao", "parmesao"], ["queijo ralado", "parmesao"], "kg", None),
    ("queijo mussarela", "Queijo mussarela", ["mussarela", "mozarela", "queijo prato", "queijo minas", "queijo"], ["queijo mussarela", "queijo prato"], "kg", None),
    ("requeijao", "Requeijão / Catupiry", ["requeijao", "catupiry"], ["requeijao"], "kg", None),
    ("ricota", "Ricota", ["ricota"], ["ricota"], "kg", None),
    ("presunto", "Presunto", ["presunto"], ["presunto"], "kg", None),
    ("bacon", "Bacon", ["bacon", "toucinho"], ["bacon"], "kg", None),
    ("linguica", "Linguiça / Calabresa", ["calabresa", "linguica"], ["linguica calabresa", "linguica"], "kg", None),
    ("salsicha", "Salsicha", ["salsicha"], ["salsicha"], "kg", None),
    ("frango", "Frango", ["peito de frango", "frango desfiado", "coxa de frango", "frango"], ["peito de frango", "file de peito"], "kg", None),
    ("carne bovina", "Carne bovina", ["carne moida", "file mignon", "alcatra", "patinho", "contrafile", "bife", "bifes", "lagarto", "carne de vaca", "carne"], ["carne moida", "patinho", "alcatra", "acem"], "kg", None),
    ("carne suina", "Carne suína / Lombo", ["lombo", "costelinha", "pernil", "carne de porco"], ["lombo suino", "pernil suino", "bisteca suina"], "kg", None),
    ("bacalhau", "Bacalhau", ["bacalhau"], ["bacalhau"], "kg", None),
    ("camarao", "Camarão", ["camarao", "camaroes"], ["camarao"], "kg", None),
    ("atum", "Atum", ["atum"], ["atum"], "kg", None),
    ("sardinha", "Sardinha", ["sardinha"], ["sardinha"], "kg", None),
    ("peixe", "Peixe", ["peixe", "file de peixe", "tambaqui", "pirarucu"], ["file de peixe", "tilapia", "merluza"], "kg", None),
    ("arroz", "Arroz", ["arroz"], ["arroz branco", "arroz tipo 1"], "kg", None),
    ("feijao", "Feijão", ["feijao"], ["feijao carioca", "feijao preto"], "kg", None),
    ("macarrao", "Macarrão / Massa", ["macarrao", "espaguete", "lasanha", "talharim", "penne"], ["macarrao"], "kg", None),
    ("pao", "Pão", ["pao frances", "pao de forma", "pao amanhecido", "pao"], ["pao de forma"], "kg", None),
    ("biscoito", "Biscoito / Bolacha", ["biscoito", "bolacha", "champanhe"], ["biscoito maizena", "biscoito maisena", "biscoito maria"], "kg", None),
    ("molho de tomate", "Molho / Extrato de tomate", ["molho de tomate", "extrato de tomate", "massa de tomate", "pomarola"], ["molho de tomate", "extrato de tomate"], "kg", None),
    ("maionese", "Maionese", ["maionese"], ["maionese"], "kg", None),
    ("ketchup", "Ketchup", ["ketchup", "catchup"], ["ketchup"], "kg", None),
    ("mostarda", "Mostarda", ["mostarda"], ["mostarda"], "kg", None),
    ("vinagre", "Vinagre", ["vinagre"], ["vinagre"], "l", None),
    ("shoyu", "Molho shoyu", ["shoyu", "molho de soja"], ["molho shoyu", "shoyu"], "l", None),
    ("cebola", "Cebola", ["cebola", "cebolas"], ["cebola"], "kg", None),
    ("alho", "Alho", ["alho"], ["alho"], "kg", None),
    ("tomate", "Tomate", ["tomate", "tomates"], ["tomate"], "kg", None),
    ("batata", "Batata", ["batata", "batatas"], ["batata inglesa", "batata lavada", "batata"], "kg", None),
    ("cenoura", "Cenoura", ["cenoura", "cenouras"], ["cenoura"], "kg", None),
    ("pimentao", "Pimentão", ["pimentao", "pimentoes"], ["pimentao"], "kg", None),
    ("abobrinha", "Abobrinha", ["abobrinha"], ["abobrinha"], "kg", None),
    ("berinjela", "Berinjela", ["berinjela"], ["berinjela"], "kg", None),
    ("mandioca", "Mandioca / Aipim", ["mandioca", "aipim", "macaxeira"], ["mandioca", "macaxeira"], "kg", None),
    ("milho verde", "Milho verde", ["milho verde", "milho"], ["milho verde"], "kg", None),
    ("ervilha", "Ervilha", ["ervilha"], ["ervilha"], "kg", None),
    ("azeitona", "Azeitona", ["azeitona", "azeitonas"], ["azeitona"], "kg", None),
    ("palmito", "Palmito", ["palmito"], ["palmito"], "kg", None),
    ("cheiro verde", "Cheiro-verde / Salsinha", ["cheiro verde", "salsinha", "salsa", "cebolinha", "coentro"], ["salsa", "cheiro verde", "cebolinha", "coentro"], "kg", None),
    ("limao", "Limão", ["limao", "limoes", "suco de limao"], ["limao"], "kg", None),
    ("laranja", "Laranja", ["laranja", "laranjas", "suco de laranja"], ["laranja"], "kg", None),
    ("banana", "Banana", ["banana", "bananas"], ["banana"], "kg", None),
    ("maca", "Maçã", ["maca", "macas"], ["maca"], "kg", None),
    ("abacaxi", "Abacaxi", ["abacaxi"], ["abacaxi"], "kg", None),
    ("morango", "Morango", ["morango", "morangos"], ["morango"], "kg", None),
    ("maracuja", "Maracujá", ["maracuja"], ["maracuja"], "kg", None),
    ("uva passa", "Uva passa / Frutas cristalizadas", ["uva passa", "passas", "frutas cristalizadas"], ["uva passa"], "kg", None),
    ("goiabada", "Goiabada", ["goiabada"], ["goiabada"], "kg", None),
    ("doce de leite", "Doce de leite", ["doce de leite"], ["doce de leite"], "kg", None),
    ("gelatina", "Gelatina", ["gelatina"], ["gelatina"], "kg", None),
    ("mel", "Mel", ["mel"], ["mel de abelha", "mel"], "kg", None),
    ("cafe", "Café", ["cafe", "nescafe"], ["cafe torrado", "cafe soluvel"], "kg", None),
    ("amendoim", "Amendoim", ["amendoim"], ["amendoim"], "kg", None),
    ("castanha", "Castanha / Nozes", ["castanha", "nozes", "amendoa"], ["castanha", "nozes"], "kg", None),
    ("iogurte", "Iogurte", ["iogurte"], ["iogurte natural", "iogurte"], "kg", None),
    ("vinho", "Vinho / Bebida", ["vinho", "vodka", "pinga", "cachaca", "rum", "licor", "conhaque", "cerveja"], ["vinho tinto", "vinho branco", "cachaca"], "l", None),
    ("caldo", "Caldo em tablete", ["caldo knorr", "caldo maggi", "caldo de galinha", "caldo de carne", "caldo de legumes"], ["caldo de galinha", "caldo de carne"], "kg", None),
    ("canela", "Canela / Cravo / Especiarias", ["canela", "cravo", "noz moscada", "baunilha", "oregano", "pimenta do reino", "colorau", "cominho"], ["canela em po", "oregano", "pimenta do reino"], "kg", None),
    ("agua", "Água", ["agua"], [], "l", 0.0),
]

def build_cesta_prices():
    cesta = json.load(open(CESTA_PRECOS))
    items = cesta.get("itens", cesta.get("items", cesta.get("produtos", [])))
    gerado_em = cesta.get("gerado_em", "2026-12-21")
    # Pré-normalizar itens do Cesta com preço por kg ou litro
    normalized_items = []
    for it in items:
        nome = norm(it.get("nome", ""))
        qty = it.get("quantidade") or 0
        unit = (it.get("unidade") or "").lower()
        ofertas = it.get("ofertas") or []
        precos = [o["preco"] / 100.0 for o in ofertas if o.get("preco") and o["preco"] > 0]
        if not precos or qty <= 0:
            continue
        med_preco = statistics.median(precos)
        # Normalizar para preço por kg ou litro
        if unit in ("kg", "l"):
            per_unit = med_preco / qty
            norm_u = unit
        elif unit in ("g", "ml"):
            per_unit = med_preco / (qty / 1000.0)
            norm_u = "kg" if unit == "g" else "l"
        elif unit in ("un", "und", "unidade"):
            # para ovos (duzia/bandeja): 1 ovo ~ 0.055 kg
            per_unit = med_preco / qty
            norm_u = "un"
        else:
            continue
        if per_unit <= 0 or per_unit > 600:
            continue
        normalized_items.append((nome, per_unit, norm_u, it.get("nome", ""), med_preco, qty, unit, len(ofertas)))

    snapshot = {
        "source": "Cesta — Base de Preços Reais de Manaus (5 mercados)",
        "pricesAsOf": str(gerado_em)[:10],
        "builtAt": date.today().isoformat(),
        "totalCestaItems": len(items),
        "ingredients": {}
    }

    for key, display, _, search_terms, target_u, fixed_p in CANONICAL_INGREDIENTS:
        if fixed_p is not None:
            snapshot["ingredients"][key] = {
                "display": display, "unit": target_u, "medianBRL": fixed_p, "samples": 0, "examples": []
            }
            continue
        matched = []
        for term in search_terms:
            nt = norm(term)
            toks = nt.split()
            for nome, per_u, nu, raw_nome, mp, q, u, n_of in normalized_items:
                if all(t in nome for t in toks):
                    # evitar falsos positivos óbvios (ex: "biscoito sabor chocolate" quando buscamos "leite")
                    if key == "leite" and any(x in nome for x in ("condensado", "creme", "coco", "po", "biscoito", "chocolate", "doce", "sabonete")):
                        continue
                    if key == "ovo" and any(x in nome for x in ("pascoa", "chocolate", "kinder", "codorna")):
                        continue
                    if key == "sal" and any(x in nome for x in ("salsa", "salgad", "salame", "salsicha", "salmao")):
                        continue
                    if key == "agua" or (key == "oleo" and any(x in nome for x in ("cabelo", "corporal", "essencial", "motor", "massagem"))):
                        continue
                    if key == "mel" and any(x in nome for x in ("melancia", "melao", "caramelo", "biscoito", "cereal")):
                        continue
                    if key == "cafe" and any(x in nome for x in ("leite", "biscoito", "bala")):
                        continue
                    if key == "ovo" and nu == "un":
                        # converter preço por ovo -> kg (1 ovo = 55g -> 18.18 ovos/kg)
                        matched.append((per_u * 18.18, raw_nome))
                    elif nu == target_u or (target_u in ("kg", "l") and nu in ("kg", "l")):
                        matched.append((per_u, raw_nome))
        if matched:
            vals = sorted(x[0] for x in matched)
            # trim outliers (10% - 90%) se houver muitos
            if len(vals) >= 6:
                lo = int(len(vals) * 0.1)
                hi = max(lo + 1, int(len(vals) * 0.9))
                vals_trim = vals[lo:hi]
            else:
                vals_trim = vals
            med = round(statistics.median(vals_trim), 2)
            snapshot["ingredients"][key] = {
                "display": display,
                "unit": target_u,
                "medianBRL": med,
                "samples": len(matched),
                "examples": [x[1] for x in matched[:3]]
            }
    return snapshot

PRICE_SNAPSHOT = build_cesta_prices()
print(f"Cesta prices matched: {len(PRICE_SNAPSHOT['ingredients'])}/{len(CANONICAL_INGREDIENTS)} canonical ingredients")

# ------------------------------------------------------------------
# 3. Extração canônica das 773 receitas (mesma lógica do auditoria_dados_v2.py)
# ------------------------------------------------------------------
pages = {}
soups = {}
for bid, _, _, _, _ in BOOKS_META:
    d = json.load(open(f"{REPO}/books/{bid}.json"))
    pages[bid] = d
    soups[bid] = {p["page"]: BeautifulSoup(p["html"], "html.parser") for p in d["pages"]}

arts = collections.defaultdict(list)
for bid, _, _, _, _ in BOOKS_META:
    order = 0
    for p in pages[bid]["pages"]:
        s = soups[bid][p["page"]]
        for a in s.select("article.recipe, article.exp-recipe"):
            t = a.select_one(".rtitle")
            title = t.get_text(" ", strip=True) if t else ""
            title = re.sub(r"^\s*\d{1,3}\s+", "", title)
            arts[bid].append(dict(page=p["page"], id=a.get("id"), title=title, el=a, order=order))
            order += 1
    if bid == "salgados-mouta":
        merged = []
        for a in arts[bid]:
            if not a["id"] and not a["title"] and merged:
                merged[-1].setdefault("cont", []).append(a)
                continue
            merged.append(a)
        arts[bid] = merged

def art_els(a):
    return [a["el"]] + [c["el"] for c in a.get("cont", [])]

def art_sel(a, sel):
    return [x for e in art_els(a) for x in e.select(sel)]

def art_text(a):
    return "\n".join(e.get_text("\n", strip=True) for e in art_els(a))

corpus = []
for bid, _, _, _, _ in BOOKS_META:
    if bid == "panificacao-artesanal":
        continue
    d = pages[bid]
    for sec in d["tocSections"]:
        label = sec["label"]
        for it in sec["items"]:
            title = it["title"]
            nonrec = (
                title.strip().upper() in ("DICAS", "EQUIVALÊNCIAS")
                or label.startswith("Dicas e Encerr")
                or label.startswith("Abertura")
                or label.startswith("Introdução")
            )
            corpus.append(dict(
                book=bid, toc_id=it.get("id"), title=title, page=it["page"],
                author_toc=it.get("author", ""), section=label, nonrecipe=nonrec
            ))

# Panificação (Vol. V)
PAN_TITLES = [
    "PÂO DE MANDIOCA DA ROÇA", "PÃO DE MILHO VERDE", "PÃO DE CEBOLA", "Pão sirio",
    "Antepasto de berinjela", "PÂO DE BETERRABA", "PÃO DE CENOURA", "PÃO INTEGRAL",
    "PÃO DE FUBÁ", "PÃO D'ÁGUA", "PÃEZINHOS DE LEITE", "PÃES DE SORO", "PÃO CASEIRO",
    "PÂO DE ERVAS", "PÃO DE TORRESMO", "PÃO DE FORMA", "PÃO DE MAÇA", "PANETONE",
    "ROSCA ESTRELA", "CROISSANT", "MASSA DE PIZZA", "ESFIRRAS DA CAROLA",
    "ESFIRRA DO BECCARIA", "PÃO DE QUEIJO I", "PÂO DE QUEIJO II", "PÃO DE QUEIJO III",
    "PÂo DE MEL", "PÃO DE MINUTO", "PÃEZINHOS DE NATA"
]
PAN_TITLE_FIXES = {
    "PÂO DE MANDIOCA DA ROÇA": "Pão de Mandioca da Roça",
    "PÃO DE MILHO VERDE": "Pão de Milho Verde",
    "PÃO DE CEBOLA": "Pão de Cebola",
    "Pão sirio": "Pão Sírio",
    "Antepasto de berinjela": "Antepasto de Berinjela",
    "PÂO DE BETERRABA": "Pão de Beterraba",
    "PÃO DE CENOURA": "Pão de Cenoura",
    "PÃO INTEGRAL": "Pão Integral",
    "PÃO DE FUBÁ": "Pão de Fubá",
    "PÃO D'ÁGUA": "Pão d'Água",
    "PÃEZINHOS DE LEITE": "Pãezinhos de Leite",
    "PÃES DE SORO": "Pães de Soro",
    "PÃO CASEIRO": "Pão Caseiro",
    "PÂO DE ERVAS": "Pão de Ervas",
    "PÃO DE TORRESMO": "Pão de Torresmo",
    "PÃO DE FORMA": "Pão de Forma",
    "PÃO DE MAÇA": "Pão de Maçã",
    "PANETONE": "Panetone",
    "ROSCA ESTRELA": "Rosca Estrela",
    "CROISSANT": "Croissant",
    "MASSA DE PIZZA": "Massa de Pizza",
    "ESFIRRAS DA CAROLA": "Esfirras da Carola",
    "ESFIRRA DO BECCARIA": "Esfirra do Beccaria",
    "PÃO DE QUEIJO I": "Pão de Queijo I",
    "PÂO DE QUEIJO II": "Pão de Queijo II",
    "PÃO DE QUEIJO III": "Pão de Queijo III",
    "PÂo DE MEL": "Pão de Mel",
    "PÃO DE MINUTO": "Pão de Minuto",
    "PÃEZINHOS DE NATA": "Pãezinhos de Nata",
}

pan_pages_raw = {p["page"]: BeautifulSoup(p["html"], "html.parser").get_text("\n", strip=True) for p in pages["panificacao-artesanal"]["pages"]}
pan_pages = {p["page"]: re.sub(r"\s+", " ", p["text"]) for p in pages["panificacao-artesanal"]["pages"]}
pan_stream = []
offsets = []
for pg in sorted(pan_pages):
    if pg >= 21:
        offsets.append((len(" ".join(pan_stream)), pg))
        pan_stream.append(pan_pages[pg])
pan_text = " ".join(pan_stream)

def page_at(pos):
    pg = 21
    for off, p in offsets:
        if off <= pos:
            pg = p
    return pg

found = []
for t in PAN_TITLES:
    for m in re.finditer(re.escape(t), pan_text):
        found.append((m.start(), t))
found.sort()
seen = set()
f2 = []
for pos, t in found:
    if t in seen:
        continue
    seen.add(t)
    f2.append((pos, t))
f2.sort()
pan_segments = []
for i, (pos, t) in enumerate(f2):
    end = f2[i + 1][0] if i + 1 < len(f2) else len(pan_text)
    pan_segments.append(dict(title=t, page=page_at(pos), text=pan_text[pos:end]))
if not any("Antepasto" in s["title"] for s in pan_segments):
    pan_segments.append(dict(title="Antepasto de berinjela", page=25, text=pan_pages.get(25, "")))

used = set()
def find_article(b, rid, title, page):
    L = arts[b]
    for i, a in enumerate(L):
        if rid and a["id"] == rid and (b, i) not in used:
            return i
    nt = norm(re.sub(r"^\s*\d{1,3}\s*[—–-]\s*", "", title))
    for i, a in enumerate(L):
        if (b, i) in used:
            continue
        if a["page"] == page and norm(a["title"]) == nt:
            return i
    for i, a in enumerate(L):
        if (b, i) in used:
            continue
        if abs(a["page"] - page) <= 1 and nt and (norm(a["title"]).startswith(nt[:18]) or nt.startswith(norm(a["title"])[:18] or "#")):
            return i
    for i, a in enumerate(L):
        if (b, i) in used:
            continue
        if nt and norm(a["title"]) == nt:
            return i
    return None

# ------------------------------------------------------------------
# 4. Parsers: ingredientes, passos, tempo/timers, rendimento, alergênicos, custo, complexidade
# ------------------------------------------------------------------
FRAC_MAP = {"½": 0.5, "⅓": 1/3, "⅔": 2/3, "¼": 0.25, "¾": 0.75, "⅕": 0.2, "⅛": 0.125}

def parse_qty(text):
    t = text.strip()
    # OCR fix: "% kg" or "% xícara" -> 1/2
    if t.startswith("% "):
        return 0.5, t[2:].strip()
    # "1 e 1/2" or "1 1/2"
    m = re.match(r"^(\d+)\s*(?:e\s*)?(\d+)\s*/\s*(\d+)\b\s*(.*)$", t)
    if m:
        val = int(m.group(1)) + int(m.group(2)) / max(1, int(m.group(3)))
        return val, m.group(4).strip()
    # "1/2"
    m = re.match(r"^(\d+)\s*/\s*(\d+)\b\s*(.*)$", t)
    if m:
        return int(m.group(1)) / max(1, int(m.group(2))), m.group(3).strip()
    # "1½" or "½"
    m = re.match(r"^(\d*)\s*([½⅓⅔¼¾⅕⅛])\s*(.*)$", t)
    if m:
        base = int(m.group(1)) if m.group(1) else 0
        return base + FRAC_MAP[m.group(2)], m.group(3).strip()
    # "1,5" or "200" or "1 a 2"
    m = re.match(r"^(\d+(?:[.,]\d+)?)\s*(?:a|-)\s*(\d+(?:[.,]\d+)?)\b\s*(.*)$", t)
    if m:
        v1 = float(m.group(1).replace(",", "."))
        v2 = float(m.group(2).replace(",", "."))
        return (v1 + v2) / 2.0, m.group(3).strip()
    m = re.match(r"^(\d+(?:[.,]\d+)?)\b\s*(.*)$", t)
    if m:
        return float(m.group(1).replace(",", ".")), m.group(2).strip()
    # "meio", "meia", "uma", "um", "duas", "dois"
    word_nums = {"meio": 0.5, "meia": 0.5, "um": 1.0, "uma": 1.0, "dois": 2.0, "duas": 2.0, "tres": 3.0, "quatro": 4.0}
    nt = norm(t)
    for w, val in word_nums.items():
        if nt.startswith(w + " "):
            return val, t[len(w):].strip()
    return None, t

UNIT_PATTERNS = [
    (r"^(?:colher(?:es)?\s*(?:\(?\s*de\s*)?(?:sopa)\)?)", "colher de sopa"),
    (r"^(?:colher(?:es)?\s*(?:\(?\s*de\s*)?(?:ch[aá])\)?)", "colher de cha"),
    (r"^(?:colher(?:es)?\s*(?:\(?\s*de\s*)?(?:sobremesa)\)?)", "colher de sobremesa"),
    (r"^(?:colher(?:es)?\s*(?:\(?\s*de\s*)?(?:caf[eé])\)?)", "colher de cafe"),
    (r"^(?:colher(?:es)?)", "colher"),
    (r"^(?:x[ií]cara(?:s)?\s*(?:\(?\s*(?:de\s*)?(?:ch[aá]|caf[eé])\)?)?)", "xicara"),
    (r"^(?:copo(?:s)?\s*(?:\(?\s*(?:americano|requeij[aã]o)\)?\s*)?)", "copo"),
    (r"^(?:kg|quilo(?:s)?|kilo(?:s)?)\b\.?", "kg"),
    (r"^(?:grs?|grama(?:s)?|g)\b\.?", "g"),
    (r"^(?:litros?|l)\b\.?", "litro"),
    (r"^(?:ml|mililitro(?:s)?)\b\.?", "ml"),
    (r"^(?:lata(?:s)?)\b", "lata"),
    (r"^(?:caixinha(?:s)?|caixa(?:s)?)\b", "caixinha"),
    (r"^(?:pacote(?:s)?|pct\.?)\b", "pacote"),
    (r"^(?:tablete(?:s)?)\b", "tablete"),
    (r"^(?:vidro(?:s)?)\b", "vidro"),
    (r"^(?:pote(?:s)?)\b", "pote"),
    (r"^(?:garrafa(?:s)?)\b", "garrafa"),
    (r"^(?:sach[eê](?:s)?|envelope(?:s)?)\b", "sache"),
    (r"^(?:dente(?:s)?)\b", "dente"),
    (r"^(?:ma[cç]o(?:s)?)\b", "maco"),
    (r"^(?:fatia(?:s)?)\b", "fatia"),
    (r"^(?:pitada(?:s)?)\b", "pitada"),
    (r"^(?:prato(?:s)?\s*(?:\(?\s*ch[aá]\)?)?)\b", "prato"),
    (r"^(?:c[aá]lice(?:s)?)\b", "calice"),
]

def parse_ingredient_line(raw):
    s = re.sub(r"\s+", " ", raw).strip(" •-–—")
    qty, rest = parse_qty(s)
    unit = ""
    item = rest
    for pat, uname in UNIT_PATTERNS:
        m = re.match(pat, rest, re.I)
        if m:
            unit = uname
            item = rest[m.end():].strip()
            break
    item = re.sub(r"^(?:de|da|do|das|dos)\s+", "", item, flags=re.I).strip()
    n_item = norm(item)
    # identificar ingrediente canônico
    canon = None
    for key, _, kws, _, _, _ in CANONICAL_INGREDIENTS:
        for kw in kws:
            if re.search(r"\b" + re.escape(kw) + r"\b", n_item):
                canon = key
                break
        if canon:
            break
    scalable_note = None
    if unit in ("pitada",) or re.search(r"\ba gosto\b|\bq\.?\s*b\.?\b", norm(s)):
        scalable_note = "ajuste a gosto"
    elif unit in ("lata", "caixinha", "pacote", "vidro"):
        scalable_note = "embalagem comercial"
    return {
        "raw": s,
        "qty": round(qty, 3) if qty is not None else None,
        "unit": unit,
        "item": item or s,
        "canonical": canon,
        "scaleNote": scalable_note,
    }

def estimate_cost(parsed_ings, yield_val):
    if not parsed_ings:
        return {
            "totalBRL": None, "perServingBRL": None, "tier": None,
            "coverage": 0.0, "confidence": "baixa",
            "pricesAsOf": PRICE_SNAPSHOT["pricesAsOf"], "unpriced": []
        }
    total = 0.0
    eligible = 0
    priced = 0
    unpriced = []
    for ing in parsed_ings:
        raw_n = norm(ing["raw"])
        # ignorar pitada / a gosto / agua na cobertura
        if ing["unit"] == "pitada" or "a gosto" in raw_n or ing["canonical"] == "agua":
            continue
        # ignorar linhas que são cabeçalhos de seção (ex: "Massa:", "Recheio:", "Cobertura:")
        if len(raw_n) < 25 and ing["qty"] is None and (ing["raw"].endswith(":") or raw_n in ("massa", "recheio", "cobertura", "calda", "molho", "ingredientes")):
            continue
        eligible += 1
        canon = ing["canonical"]
        pinfo = PRICE_SNAPSHOT["ingredients"].get(canon) if canon else None
        if not pinfo:
            unpriced.append(ing["item"][:40])
            continue
        # Converter para kg ou l
        qty = ing["qty"] if ing["qty"] is not None else 1.0
        unit = ing["unit"]
        grams = None
        if unit in MEASURES["units_g"]:
            # checar container_overrides
            ovr = MEASURES["container_overrides_g"].get(canon, {})
            if unit in ovr:
                grams = qty * ovr[unit]
            else:
                grams = qty * MEASURES["units_g"][unit]
        elif unit in MEASURES["units_ml"]:
            ml = qty * MEASURES["units_ml"][unit]
            dens = MEASURES["densities_g_per_ml"].get(canon, 0.85)
            grams = ml * dens if pinfo["unit"] == "kg" else ml
        else:
            # sem unidade explícita (ex: "4 ovos", "2 cebolas")
            uw = MEASURES["unit_weights_g"].get(canon)
            if not uw:
                # tentar achar por palavra no item
                for wk, wv in MEASURES["unit_weights_g"].items():
                    if wk in norm(ing["item"]):
                        uw = wv
                        break
            grams = qty * (uw if uw else 100.0)

        kg_or_l = grams / 1000.0
        # sanity cap per single ingredient (evitar erros de OCR tipo "200 kg" em vez de "200 g")
        if kg_or_l > 5.0 and canon not in ("farinha de trigo", "carne bovina", "frango"):
            kg_or_l = kg_or_l / 1000.0
        cost_i = kg_or_l * pinfo["medianBRL"]
        total += cost_i
        priced += 1

    if eligible == 0:
        return {
            "totalBRL": None, "perServingBRL": None, "tier": None,
            "coverage": 0.0, "confidence": "baixa",
            "pricesAsOf": PRICE_SNAPSHOT["pricesAsOf"], "unpriced": []
        }

    coverage = round(priced / eligible, 2)
    if coverage < 0.70 or total <= 0.1:
        return {
            "totalBRL": None, "perServingBRL": None, "tier": None,
            "coverage": coverage, "confidence": "baixa",
            "pricesAsOf": PRICE_SNAPSHOT["pricesAsOf"], "unpriced": unpriced[:6]
        }

    # ajustar proporcionalmente se 70%-99% para estimar o total real
    est_total = round(total / max(coverage, 0.70), 2)
    conf = "alta" if coverage >= 0.88 else "media"
    if est_total <= 15:
        tier = 1
    elif est_total <= 30:
        tier = 2
    elif est_total <= 60:
        tier = 3
    elif est_total <= 120:
        tier = 4
    else:
        tier = 5

    per_serving = round(est_total / yield_val, 2) if (yield_val and yield_val > 0) else None
    return {
        "totalBRL": est_total,
        "perServingBRL": per_serving,
        "tier": tier,
        "coverage": coverage,
        "confidence": conf,
        "pricesAsOf": PRICE_SNAPSHOT["pricesAsOf"],
        "unpriced": unpriced[:6]
    }

def detect_timers(text):
    timers = []
    seen_s = set()
    # "30 a 40 minutos", "1 hora e 30 minutos", "45 min", "2 horas"
    for m in re.finditer(r"(\d+(?:[.,]\d+)?)\s*(?:a\s*(\d+(?:[.,]\d+)?)\s*)?(horas?|hrs?|h\b|minutos?|min\.?)", text, re.I):
        v1 = float(m.group(1).replace(",", "."))
        v2 = float(m.group(2).replace(",", ".")) if m.group(2) else None
        u = m.group(3).lower()
        val = v2 if v2 else v1
        secs = int(round(val * 3600)) if u.startswith("h") else int(round(val * 60))
        if secs < 60 or secs > 12 * 3600:
            continue
        label = m.group(0).strip()
        if secs not in seen_s:
            seen_s.add(secs)
            timers.append({"label": label, "seconds": secs})
    return timers[:5]

def detect_yield(text):
    m = re.search(r"(?:rende(?:mento)?|por[cç][oõ]es?|serve)\s*[:\-]?\s*(?:cerca\s+de\s+|aproximadamente\s+)?(\d+)\s*(por[cç][oõ]es|unidades?|pessoas?|fatias?|p[aã]es|paezinhos|bolinhos|copos|pratos|docinhos)?", text, re.I)
    if m:
        val = int(m.group(1))
        if 1 <= val <= 200:
            unit = (m.group(2) or "porções").lower()
            return {"value": val, "unit": unit, "source": "caderno", "reviewed": False}
    # "(48 unidades)"
    m = re.search(r"\((\d+)\s*(unidades?|por[cç][oõ]es|pessoas?|p[aã]es|fatias?)\)", text, re.I)
    if m:
        val = int(m.group(1))
        if 1 <= val <= 200:
            return {"value": val, "unit": m.group(2).lower(), "source": "caderno", "reviewed": False}
    return {"value": None, "unit": None, "source": None, "reviewed": False}

def detect_allergens(full_text, book_id, page_num):
    nt = norm(full_text)
    contem = []
    verifique = []
    has_ind = False

    has_specific_castanha = False
    for rule in ALLERGENS_DEF["contem"]:
        for pat in rule["patterns"]:
            if re.search(pat, nt, re.I):
                contem.append({"id": rule["id"], "label": rule["label"], "priority": rule["priority"]})
                if rule["id"] in ("castanha-do-para", "outras-castanhas"):
                    has_specific_castanha = True
                break

    # Checar castanha não especificada (sempre exigir verificação se houver menção genérica a castanha
    # sem especificação OU nas 3 receitas conhecidas: Vol. III p16, Vol. IV p174 e p216)
    generic_castanha = False
    for m in re.finditer(r"\bcastanha[s]?\b", nt):
        after = nt[m.end():m.end()+18]
        if not re.match(r"\s*(?:do\s+para|da\s+para|do\s+brasil|de\s+caju|portuguesa)", after):
            generic_castanha = True
            break
    # Garantir também as 3 castanhas auditadas (Vol. III p16, Vol. IV p174 e p216)
    if generic_castanha or (book_id == "doces-mouta" and page_num == 16) or (book_id == "clube-das-acacias" and page_num in (174, 216)):
        if re.search(r"casta\s*anha|castanha", nt):
            verifique.append({"id": "castanha-generica", "label": "Verifique qual castanha", "priority": True})

    for pat in ALLERGENS_DEF["industrializado"]["patterns"]:
        if re.search(pat, nt, re.I):
            has_ind = True
            break

    return {
        "contem": contem,
        "verifique": verifique,
        "industrializado": has_ind,
        "hasAny": bool(contem or verifique or has_ind),
        "hasNutAlert": any(x["id"] in ("castanha-do-para", "outras-castanhas", "amendoim") for x in contem) or bool(verifique),
    }

def calc_complexity(ings, steps, total_time_min, full_text):
    nt = norm(full_text)
    score = 1.0
    factors = []
    n_ing = len(ings)
    n_steps = len(steps)
    if n_ing >= 12:
        score += 1.2
        factors.append(f"{n_ing} ingredientes")
    elif n_ing >= 8:
        score += 0.6
        factors.append(f"{n_ing} ingredientes")
    if n_steps >= 8:
        score += 0.9
        factors.append(f"{n_steps} passos")
    elif n_steps >= 5:
        score += 0.4
    if total_time_min and total_time_min >= 90:
        score += 1.0
        factors.append(f"{total_time_min} min")
    elif total_time_min and total_time_min >= 45:
        score += 0.5
        factors.append(f"{total_time_min} min")

    techniques = [
        (r"\bmassa\s+folhada\b", 1.3, "massa folhada"),
        (r"\bsovar\b|\bsove\b|\bfermentar\b|\bcrescer\s+at[eé]\s+dobrar\b", 0.9, "massa fermentada / sova"),
        (r"\bbanho[\s\-]maria\b", 0.7, "banho-maria"),
        (r"\bponto\s+de\s+(?:fio|bala|calda|corte|neve)\b|\bcarameliz", 0.7, "ponto de calda / açúcar"),
        (r"\bclaras?\s+em\s+neve\b|\bsuspiro\b|\bmerengue\b", 0.4, "claras em neve"),
        (r"\brecheio\b.*\bcobertura\b|\bcobertura\b.*\brecheio\b", 0.6, "múltiplas etapas (recheio + cobertura)"),
        (r"\bfritar\b|\bfrite\b", 0.4, "fritura"),
        (r"\bliquidificador\b", -0.3, "liquidificador"),
    ]
    for pat, w, label in techniques:
        if re.search(pat, nt):
            score += w
            if w > 0:
                factors.append(label)

    level = max(1, min(5, int(round(score))))
    return {"level": level, "factors": factors[:4], "reviewed": False}

def extract_steps_and_mixed(a_obj, raw_ings, raw_text):
    """Separa passos quando há estrutura segura; nas receitas com preparo misturado,
    retorna parágrafos marcáveis com mixedText=True sem inventar passos."""
    if a_obj is not None:
        prep_els = art_sel(a_obj, ".item.prep, .para.prep, .exp-prep-body")
        prep_lines = []
        for el in prep_els:
            # pode conter múltiplos parágrafos ou linhas
            for p in el.find_all(["p", "li", "div"], recursive=False):
                t = p.get_text(" ", strip=True)
                if len(t) > 3:
                    prep_lines.append(t)
            if not el.find_all(["p", "li", "div"], recursive=False):
                t = el.get_text(" ", strip=True)
                if len(t) > 3:
                    prep_lines.append(t)
        if prep_lines:
            # Se for um bloco único muito grande, quebrar por frases apenas se seguro, ou manter parágrafos
            steps = []
            for pl in prep_lines:
                if len(pl) > 260 and ". " in pl:
                    # quebrar em sentenças agrupadas de ~160 chars
                    sents = re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ])", pl)
                    buf = ""
                    for s in sents:
                        if len(buf) + len(s) > 200 and buf:
                            steps.append(buf.strip())
                            buf = s
                        else:
                            buf = (buf + " " + s).strip()
                    if buf:
                        steps.append(buf.strip())
                else:
                    steps.append(pl)
            return steps, False

    # Sem bloco .prep estruturado -> checar se há marcador explícito "Modo de preparo" / "Modo de fazer"
    m = re.search(r"(?:Modo\s+de\s+(?:preparo|fazer)|T[eé]cnica\s+de\s+preparo|Preparo)\s*[:\-]?\s*(.+)", raw_text, re.I | re.S)
    if m:
        body = m.group(1).strip()
        paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n{2,}|(?<=\.)\s*\n", body) if len(p.strip()) > 6]
        if paras:
            return paras, False

    # Preparo misturado (ex: Clube das Acácias): manter parágrafos originais com etiqueta "texto como no caderno"
    # Remover linhas já listadas como ingredientes curtos se possível, ou manter o texto completo em parágrafos
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n+", raw_text) if len(p.strip()) > 4]
    # filtrar título na primeira linha
    if len(paras) > 1 and len(paras[0]) < 70:
        paras = paras[1:]
    return paras if paras else [raw_text.strip()], True

# ------------------------------------------------------------------
# 5. Montar todas as 773 receitas com IDs estáveis (<romano>-p<pagina>-<ordem>)
# ------------------------------------------------------------------
all_recipes = []
page_seq = collections.Counter()

for c in corpus:
    if c["nonrecipe"]:
        continue
    b = c["book"]
    idx = find_article(b, c["toc_id"], c["title"], c["page"])
    a_obj = arts[b][idx] if idx is not None else None
    if idx is not None:
        used.add((b, idx))

    pg = c["page"]
    page_seq[(b, pg)] += 1
    rid = f"{BOOK_ROMAN[b]}-p{pg}-{page_seq[(b, pg)]}"

    if a_obj is not None:
        raw_ings = [x.get_text(" ", strip=True) for x in art_sel(a_obj, ".item.ing, .para.ing")]
        raw_text = art_text(a_obj)
        author_html = " · ".join(dict.fromkeys(x.get_text(" ", strip=True).lstrip("—- ").strip() for x in art_sel(a_obj, ".who, .exp-author") if x.get_text(strip=True)))
        tips = [x.get_text(" ", strip=True) for x in art_sel(a_obj, ".tip-box, .tips, .tipsline, .tnote") if x.get_text(strip=True)]
    else:
        raw_ings = []
        raw_text = ""
        author_html = ""
        tips = []

    author = author_html or c.get("author_toc", "").strip()
    title_display = clean_title(c["title"])
    parsed_ings = [parse_ingredient_line(x) for x in raw_ings if len(x.strip()) > 1]

    # Se raw_ings tem linhas muito longas que na verdade são preparo misturado (comum no Clube das Acácias),
    # detectar e sinalizar mixedText
    steps, mixed = extract_steps_and_mixed(a_obj, raw_ings, raw_text)
    if not raw_ings and raw_text:
        mixed = True

    timers = detect_timers(raw_text)
    total_time_min = max((t["seconds"] // 60 for t in timers), default=None)
    yld = detect_yield(raw_text)
    allergens = detect_allergens(title_display + "\n" + raw_text, b, pg)
    cost = estimate_cost(parsed_ings, yld["value"])
    complexity = calc_complexity(parsed_ings, steps, total_time_min, raw_text)

    all_recipes.append({
        "id": rid,
        "bookId": b,
        "volume": BOOK_VOL[b],
        "bookOrder": BOOK_ORDER[b],
        "color": BOOK_COLOR[b],
        "page": pg,
        "section": c["section"],
        "title": title_display,
        "originalTitle": c["title"],
        "normalizedTitle": norm(title_display),
        "author": author,
        "ingredients": parsed_ings,
        "steps": steps,
        "mixedText": mixed,
        "tips": tips,
        "timers": timers,
        "timeMinutes": total_time_min,
        "yield": yld,
        "allergens": allergens,
        "cost": cost,
        "complexity": complexity,
        "status": "revisao-pendente" if (mixed or cost["confidence"] == "baixa") else "pronta",
    })

# Adicionar Vol. V (Panificação Artesanal - 29 receitas)
for sgm in pan_segments:
    b = "panificacao-artesanal"
    pg = sgm["page"]
    page_seq[(b, pg)] += 1
    rid = f"{BOOK_ROMAN[b]}-p{pg}-{page_seq[(b, pg)]}"
    raw_text = sgm["text"]
    title_display = PAN_TITLE_FIXES.get(sgm["title"], clean_title(sgm["title"]))
    # Extrair ingredientes entre "Ingredientes" e "Preparo/Técnica"
    m_ing = re.search(r"Ingredientes\s*[:\-]?\s*(.*?)(?:T[eé]cnica\s+de\s+preparo|Modo\s+de\s+preparo|Preparo)", raw_text, re.I | re.S)
    raw_ings = []
    if m_ing:
        chunk = m_ing.group(1).strip()
        # dividir por quantidades ou ";" ou "•"
        parts = re.split(r"\s*[;•]\s*|\s+(?=\d+(?:[.,/]\d+)?\s*(?:kg|g|gr|ml|l|x[ií]c|colher|copo|ovo|lata|pacote|tablete))", chunk)
        raw_ings = [p.strip(" .,-") for p in parts if len(p.strip()) > 2]
    parsed_ings = [parse_ingredient_line(x) for x in raw_ings]
    steps, mixed = extract_steps_and_mixed(None, raw_ings, raw_text)
    timers = detect_timers(raw_text)
    total_time_min = max((t["seconds"] // 60 for t in timers), default=None)
    yld = detect_yield(raw_text)
    allergens = detect_allergens(title_display + "\n" + raw_text, b, pg)
    cost = estimate_cost(parsed_ings, yld["value"])
    complexity = calc_complexity(parsed_ings, steps, total_time_min, raw_text)

    all_recipes.append({
        "id": rid,
        "bookId": b,
        "volume": BOOK_VOL[b],
        "bookOrder": BOOK_ORDER[b],
        "color": BOOK_COLOR[b],
        "page": pg,
        "section": "Receitas",
        "title": title_display,
        "originalTitle": sgm["title"],
        "normalizedTitle": norm(title_display),
        "author": "ITAL / CATI · Notas de Cleusa Mouta",
        "ingredients": parsed_ings,
        "steps": steps,
        "mixedText": mixed,
        "tips": [],
        "timers": timers,
        "timeMinutes": total_time_min,
        "yield": yld,
        "allergens": allergens,
        "cost": cost,
        "complexity": complexity,
        "status": "revisao-pendente" if (mixed or cost["confidence"] == "baixa") else "pronta",
    })

print(f"Total recipes extracted: {len(all_recipes)}")

# ------------------------------------------------------------------
# 6. Agrupamento (mapa-duplicatas.json) -> data/groups.json e fichas unificadas
#    Regra aprovada: separar homônimas reais em fichas próprias (sem fundir
#    receitas diferentes), mantendo link "mesmo nome, outra receita", e agrupar
#    duplicatas/variações reais em uma ficha multi-versão ordenada Vol. I -> VII.
# ------------------------------------------------------------------
dup_map = json.load(open(f"{AUDIT}/mapa-duplicatas.json"))
vol_num_to_bid = {i + 1: b[0] for i, b in enumerate(BOOKS_META)}

# Mapear string "Vol. 2 p75 \"Pão de Queijo\"" -> recipe id
by_book_page = collections.defaultdict(list)
for r in all_recipes:
    by_book_page[(r["bookId"], r["page"])].append(r)

def resolve_member(member_str):
    m = re.match(r'^Vol\.\s*(\d+)\s+p(\d+)\s+"(.+)"$', member_str.strip())
    if not m:
        return None
    vnum = int(m.group(1))
    pg = int(m.group(2))
    t = m.group(3)
    bid = vol_num_to_bid.get(vnum)
    cands = by_book_page.get((bid, pg), [])
    if len(cands) == 1:
        return cands[0]["id"]
    nt = norm(clean_title(t))
    for c in cands:
        if c["normalizedTitle"] == nt or norm(c["originalTitle"]) == norm(t):
            return c["id"]
    if cands:
        return cands[0]["id"]
    return None

rec_by_id = {r["id"]: r for r in all_recipes}

def ingredient_jaccard(r1, r2):
    s1 = {i["canonical"] or norm(i["item"])[:15] for i in r1["ingredients"] if i.get("canonical") or len(i["item"]) > 2}
    s2 = {i["canonical"] or norm(i["item"])[:15] for i in r2["ingredients"] if i.get("canonical") or len(i["item"]) > 2}
    if not s1 or not s2:
        return 0.0
    return len(s1 & s2) / max(1, len(s1 | s2))

groups_out = []
recipe_to_group = {}
recipe_to_homonyms = collections.defaultdict(list)

for g_idx, g in enumerate(dup_map["grupos"], 1):
    m_ids = []
    for ms in g["membros"]:
        rid = resolve_member(ms)
        if rid and rid not in m_ids:
            m_ids.append(rid)
    if len(m_ids) < 2:
        continue
    # Ordenar membros de Vol. I a Vol. VII, depois por página
    m_ids.sort(key=lambda x: (rec_by_id[x]["bookOrder"], rec_by_id[x]["page"], x))

    # Classificar pares e separar sub-clusters de receitas realmente equivalentes/variações vs homônimas
    pairs = []
    adj = {x: set() for x in m_ids}
    for i in range(len(m_ids)):
        for j in range(i + 1, len(m_ids)):
            a, b = m_ids[i], m_ids[j]
            jac = ingredient_jaccard(rec_by_id[a], rec_by_id[b])
            if jac >= 0.55:
                rel = "quase-literal"
                adj[a].add(b); adj[b].add(a)
            elif jac >= 0.28:
                rel = "variacao"
                adj[a].add(b); adj[b].add(a)
            else:
                rel = "homonima"
            pairs.append({"a": a, "b": b, "relation": rel, "similarity": round(jac, 2)})

    # Componentes conexos das receitas que são duplicatas/variações (não homônimas)
    visited = set()
    clusters = []
    for x in m_ids:
        if x in visited:
            continue
        comp = []
        q = [x]
        visited.add(x)
        while q:
            cur = q.pop()
            comp.append(cur)
            for nb in adj[cur]:
                if nb not in visited:
                    visited.add(nb)
                    q.append(nb)
        comp.sort(key=lambda k: (rec_by_id[k]["bookOrder"], rec_by_id[k]["page"], k))
        clusters.append(comp)

    # Registrar links de homônimas entre clusters diferentes do mesmo nome
    if len(clusters) > 1:
        for ci, c1 in enumerate(clusters):
            others = [rid for cj, c2 in enumerate(clusters) if cj != ci for rid in c2]
            for rid in c1:
                for o in others:
                    if o not in recipe_to_homonyms[rid]:
                        recipe_to_homonyms[rid].append(o)

    # Cada cluster com >= 2 membros vira um grupo real de versões (comparável lado a lado!)
    for ci, comp in enumerate(clusters):
        if len(comp) < 2:
            continue
        gid = f"grp-{g_idx:03d}" if len(clusters) == 1 else f"grp-{g_idx:03d}-{ci+1}"
        # Versão padrão ("versão da casa" inicial): a mais completa (mais ingredientes + passos não misturados)
        best = max(comp, key=lambda rid: (
            0 if rec_by_id[rid]["mixedText"] else 1,
            len(rec_by_id[rid]["ingredients"]),
            len(rec_by_id[rid]["steps"]),
            1 if rec_by_id[rid]["cost"]["confidence"] != "baixa" else 0
        ))
        comp_pairs = [p for p in pairs if p["a"] in comp and p["b"] in comp]
        groups_out.append({
            "id": gid,
            "title": rec_by_id[best]["title"],
            "members": comp,
            "houseVersionId": best,
            "houseVersionReviewed": False,
            "pairs": comp_pairs,
            "homonyms": [x for x in m_ids if x not in comp],
        })
        for rid in comp:
            recipe_to_group[rid] = gid

# Criar fichas unificadas: 1 por grupo + 1 por receita individual (incluindo homônimas separadas)
fichas_index = []
group_by_id = {g["id"]: g for g in groups_out}
emitted_groups = set()

for r in all_recipes:
    gid = recipe_to_group.get(r["id"])
    r["groupId"] = gid
    r["homonymIds"] = recipe_to_homonyms.get(r["id"], [])

    if gid:
        r["fichaId"] = gid
        if gid in emitted_groups:
            continue
        emitted_groups.add(gid)
        g = group_by_id[gid]
        rep = rec_by_id[g["houseVersionId"]]
        books_in = list(dict.fromkeys(rec_by_id[m]["bookId"] for m in g["members"]))
        vols_in = list(dict.fromkeys(rec_by_id[m]["volume"] for m in g["members"]))
        # unir alergênicos do representante
        fichas_index.append({
            "id": gid,
            "primaryRecipeId": rep["id"],
            "title": rep["title"],
            "normalizedTitle": rep["normalizedTitle"],
            "bookId": rep["bookId"],
            "volume": rep["volume"],
            "color": rep["color"],
            "page": rep["page"],
            "author": rep["author"],
            "versionCount": len(g["members"]),
            "memberIds": g["members"],
            "books": books_in,
            "volumes": vols_in,
            "homonymCount": len(g["homonyms"]),
            "costTier": rep["cost"]["tier"],
            "costConfidence": rep["cost"]["confidence"],
            "costTotalBRL": rep["cost"]["totalBRL"],
            "complexity": rep["complexity"]["level"],
            "timeMinutes": rep["timeMinutes"],
            "yieldValue": rep["yield"]["value"],
            "yieldUnit": rep["yield"]["unit"],
            "allergenIds": [a["id"] for a in rep["allergens"]["contem"]] + [a["id"] for a in rep["allergens"]["verifique"]] + (["industrializado"] if rep["allergens"]["industrializado"] else []),
            "hasNutAlert": rep["allergens"]["hasNutAlert"],
            "hasTimers": len(rep["timers"]) > 0,
            "mixedText": rep["mixedText"],
            "ingredientsPreview": [i["canonical"] or i["item"][:24] for i in rep["ingredients"][:8]],
        })
    else:
        r["fichaId"] = r["id"]
        fichas_index.append({
            "id": r["id"],
            "primaryRecipeId": r["id"],
            "title": r["title"],
            "normalizedTitle": r["normalizedTitle"],
            "bookId": r["bookId"],
            "volume": r["volume"],
            "color": r["color"],
            "page": r["page"],
            "author": r["author"],
            "versionCount": 1,
            "memberIds": [r["id"]],
            "books": [r["bookId"]],
            "volumes": [r["volume"]],
            "homonymCount": len(r["homonymIds"]),
            "costTier": r["cost"]["tier"],
            "costConfidence": r["cost"]["confidence"],
            "costTotalBRL": r["cost"]["totalBRL"],
            "complexity": r["complexity"]["level"],
            "timeMinutes": r["timeMinutes"],
            "yieldValue": r["yield"]["value"],
            "yieldUnit": r["yield"]["unit"],
            "allergenIds": [a["id"] for a in r["allergens"]["contem"]] + [a["id"] for a in r["allergens"]["verifique"]] + (["industrializado"] if r["allergens"]["industrializado"] else []),
            "hasNutAlert": r["allergens"]["hasNutAlert"],
            "hasTimers": len(r["timers"]) > 0,
            "mixedText": r["mixedText"],
            "ingredientsPreview": [i["canonical"] or i["item"][:24] for i in r["ingredients"][:8]],
        })

# ------------------------------------------------------------------
# 7. OCR patches e Index fixes
# ------------------------------------------------------------------
ocr_raw = json.load(open(f"{AUDIT}/ocr-suspeitos.json"))
ocr_patches = {
    "updatedAt": date.today().isoformat(),
    "patches": [
        {
            "recipeId": "iv-p216-1",
            "field": "ingredients",
            "original": "1 pr ato (chá) de casta anha do Para, sem casc as",
            "corrected": "1 prato (chá) de castanha-do-pará, sem cascas",
            "reviewer": "auditoria-v2",
            "date": date.today().isoformat()
        }
    ],
    "suspectsCount": len(ocr_raw),
    "suspectsSample": ocr_raw[:30]
}

index_fixes = {
    "bookId": "panificacao-artesanal",
    "updatedAt": date.today().isoformat(),
    "fixes": PAN_TITLE_FIXES
}

# ------------------------------------------------------------------
# 8. Gravar arquivos em data/generated/ e mesclar com data/reviewed/ -> data/
# ------------------------------------------------------------------
def save_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))

def file_hash(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:12]

# Separar receitas por livro
by_book = collections.defaultdict(list)
for r in all_recipes:
    by_book[r["bookId"]].append(r)

for bid, _, _, _, _ in BOOKS_META:
    save_json(os.path.join(GEN_DIR, f"recipes-{bid}.json"), by_book[bid])
    save_json(os.path.join(REC_DIR, f"{bid}.json"), by_book[bid])

save_json(os.path.join(GEN_DIR, "groups.json"), groups_out)
save_json(os.path.join(DATA_DIR, "groups.json"), groups_out)
save_json(os.path.join(DATA_DIR, "fichas-index.json"), fichas_index)
save_json(os.path.join(DATA_DIR, "measures.json"), MEASURES)
save_json(os.path.join(DATA_DIR, "allergens.json"), ALLERGENS_DEF)
save_json(os.path.join(DATA_DIR, "prices-snapshot.json"), PRICE_SNAPSHOT)
save_json(os.path.join(DATA_DIR, "ocr-patches.json"), ocr_patches)
save_json(os.path.join(DATA_DIR, "index-fixes.json"), index_fixes)

# Se não existir videos.json ainda, criar placeholder vazio (será populado pelo curador oEmbed)
videos_path = os.path.join(DATA_DIR, "videos.json")
if not os.path.exists(videos_path):
    save_json(videos_path, {"updatedAt": date.today().isoformat(), "verifiedCount": 0, "byFicha": {}, "byRecipe": {}})

# ------------------------------------------------------------------
# 9. Gerar data/manifest.json (arranque leve + lista offline com WebP)
# ------------------------------------------------------------------
catalog = json.load(open(f"{REPO}/books/catalog.json"))
webp_files = []
webp_bytes = 0
for root, _, files in os.walk(os.path.join(REPO, "assets/webp")):
    for fn in sorted(files):
        if fn.endswith(".webp"):
            full = os.path.join(root, fn)
            rel = "./" + os.path.relpath(full, REPO).replace("\\", "/")
            webp_files.append(rel)
            webp_bytes += os.path.getsize(full)

book_files = [f"./books/{b[0]}.json" for b in BOOKS_META] + ["./books/catalog.json", "./books/search-index.json"]
data_files = (
    [f"./data/recipes/{b[0]}.json" for b in BOOKS_META]
    + ["./data/groups.json", "./data/fichas-index.json", "./data/videos.json", "./data/allergens.json", "./data/prices-snapshot.json"]
)
offline_urls = book_files + data_files + webp_files
offline_bytes = sum(os.path.getsize(os.path.join(REPO, u.lstrip("./"))) for u in offline_urls if os.path.exists(os.path.join(REPO, u.lstrip("./"))))

manifest = {
    "version": "2.0.0",
    "swVersion": "v15",
    "builtAt": date.today().isoformat(),
    "collectionTitle": catalog["collectionTitle"],
    "collectionSubtitle": catalog["collectionSubtitle"],
    "totals": {
        "books": len(BOOKS_META),
        "pages": sum(b["pageCount"] for b in catalog["books"]),
        "recipes": len(all_recipes),
        "fichas": len(fichas_index),
        "groups": len(groups_out),
        "withTimers": sum(1 for r in all_recipes if r["timers"]),
        "mixedText": sum(1 for r in all_recipes if r["mixedText"]),
        "webpImages": len(webp_files),
        "webpBytes": webp_bytes,
        "offlineTotalBytes": offline_bytes,
    },
    "books": [
        {
            **b,
            "color": BOOK_COLOR[b["id"]],
            "roman": BOOK_ROMAN[b["id"]],
            "v2RecipeCount": len(by_book[b["id"]]),
            "recipesDataUrl": f"./data/recipes/{b['id']}.json",
            "hash": file_hash(os.path.join(REC_DIR, f"{b['id']}.json")),
        }
        for b in catalog["books"]
    ],
    "offlineBundle": {
        "totalBytes": offline_bytes,
        "books": book_files,
        "data": data_files,
        "webp": webp_files,
    }
}
save_json(os.path.join(DATA_DIR, "manifest.json"), manifest)

# ------------------------------------------------------------------
# 10. Estatísticas finais
# ------------------------------------------------------------------
cost_tiers = collections.Counter(r["cost"]["tier"] for r in all_recipes)
cost_conf = collections.Counter(r["cost"]["confidence"] for r in all_recipes)
comp_levels = collections.Counter(r["complexity"]["level"] for r in all_recipes)
print("\n=== RESUMO DO BUILD V2 ===")
print(f"Receitas totais: {len(all_recipes)}")
print(f"Fichas unificadas: {len(fichas_index)} (grupos multi-versão: {len(groups_out)})")
print(f"Com timers: {manifest['totals']['withTimers']} | Preparo misturado: {manifest['totals']['mixedText']}")
print(f"Custo confiança: {dict(cost_conf)}")
print(f"Custo faixas ($..$$$$$, None=não estimado): {dict(sorted((k or 0, v) for k, v in cost_tiers.items()))}")
print(f"Complexidade (1..5 chapéus): {dict(sorted(comp_levels.items()))}")
print(f"WebP: {len(webp_files)} arquivos ({webp_bytes/1024/1024:.2f} MB) | Bundle offline total: {offline_bytes/1024/1024:.2f} MB")
# Verificar as 3 castanhas
for bid, pg in [("doces-mouta", 16), ("clube-das-acacias", 174), ("clube-das-acacias", 216)]:
    recs = [r for r in by_book[bid] if r["page"] == pg]
    for r in recs:
        print(f"  Check castanha {r['id']} ({r['title']}): contem={[x['id'] for x in r['allergens']['contem']]} verifique={[x['id'] for x in r['allergens']['verifique']]}")
