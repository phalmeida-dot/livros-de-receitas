
import json, os, html, math

REPO = "/workspace/livros-de-receitas"
os.makedirs(f"{REPO}/books", exist_ok=True)
os.makedirs(f"{REPO}/print", exist_ok=True)

with open("/workspace/livro-receitas-experimentadas/receitas_experimentadas.json", encoding="utf-8") as f:
    src = json.load(f)

recipes = src["recipes"]
doces = [r for r in recipes if r["category"] == "doces"]
salgados = [r for r in recipes if r["category"] == "salgados"]
dicas = src["dicas"]
poema = src["poema"]

def esc(s):
    return html.escape(str(s or ""))

# Assign page numbers cleanly:
# Page 1: Cover
# Pages 2-3: Índice Doces (20 + 17 = 37)
# Pages 4-5: Índice Salgados (20 + 20 = 40) + extras
# Page 6: Section Opener DOCES
# Pages 7..43: 37 Doces (page = 7 + i)
# Page 44: Section Opener SALGADOS
# Pages 45..84: 40 Salgados (page = 45 + i)
# Pages 85-86: Dicas Culinárias (11 + 10 = 21)
# Page 87: Poema A Mãe da Criança Excepcional

for i, r in enumerate(doces):
    r["bookPage"] = 7 + i
for i, r in enumerate(salgados):
    r["bookPage"] = 45 + i

dicas_page_1 = 85
dicas_page_2 = 86
poema_page = 87

# Subtle faded typographic culinary watermark SVG for empty space on pages without original illustration
WATERMARK_SVG = """<svg class="exp-wm-svg" viewBox="0 0 240 90" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <g fill="none" stroke="#b8903f" stroke-width="1.1" opacity="0.24">
    <path d="M20,45 Q70,45 100,45 M140,45 Q170,45 220,45"/>
    <path d="M120,16 C112,28 106,36 106,45 C106,54 112,62 120,74 C128,62 134,54 134,45 C134,36 128,28 120,16 Z"/>
    <path d="M96,45 C103,38 111,34 120,34 C129,34 137,38 144,45 C137,52 129,56 120,56 C111,56 103,52 96,45 Z"/>
    <circle cx="120" cy="45" r="3.5" fill="#b8903f"/>
    <circle cx="72" cy="45" r="2" fill="#b8903f"/>
    <circle cx="168" cy="45" r="2" fill="#b8903f"/>
  </g>
</svg>"""

pages = []

# --- PAGE 1: COVER ---
cover_html = """<div class="pgw exp-page exp-cover-page" data-p="1">
  <div class="exp-cover">
    <div class="exp-cover-outer">
      <div class="exp-cover-inner">
        <div class="exp-cover-top">COLEÇÃO DE FAMÍLIA</div>
        <div class="exp-cover-orn">❦</div>
        <div class="exp-cover-title-wrap">
          <div class="exp-cover-kicker">CADERNO HISTÓRICO</div>
          <h1 class="exp-cover-title">Receitas<br><em>Experimentadas</em></h1>
          <div class="exp-cover-rule"></div>
          <div class="exp-cover-sub">Doces · Salgados · Dicas Culinárias</div>
        </div>
        <div class="exp-cover-emblem" aria-hidden="true">
          <svg viewBox="0 0 180 60" width="140" height="46" xmlns="http://www.w3.org/2000/svg">
            <g fill="none" stroke="#d8b870" stroke-width="1.2">
              <path d="M12,30 L68,30 M112,30 L168,30"/>
              <path d="M90,10 C82,19 78,24 78,30 C78,36 82,41 90,50 C98,41 102,36 102,30 C102,24 98,19 90,10 Z"/>
              <circle cx="90" cy="30" r="3.5" fill="#d8b870"/>
              <circle cx="62" cy="30" r="2" fill="#d8b870"/>
              <circle cx="118" cy="30" r="2" fill="#d8b870"/>
            </g>
          </svg>
        </div>
        <div class="exp-cover-foot">
          <div class="exp-cover-meta">77 Receitas Transcritas do Original</div>
          <div class="exp-cover-ed">APAE — 25 Anos · 3ª Edição</div>
        </div>
      </div>
    </div>
  </div>
</div>"""
pages.append({"page": 1, "html": cover_html, "text": "Receitas Experimentadas Doces Salgados Dicas Culinárias APAE 25 Anos 3ª Edição"})

# Helper for TOC pages
def build_toc_page(page_num, section_title, subtitle, items, extra_footer="", extra_items=None):
    lis = []
    for r in items:
        who = f' <span class="who">({esc(r["author"].rstrip("."))})</span>' if r.get("author") else ""
        lis.append(
            f'<li><a href="#p-{r["bookPage"]}" data-goto-page="{r["bookPage"]}">'
            f'<span class="iname">{esc(r["title"])}{who}</span>'
            f'<span class="dots"></span>'
            f'<span class="ipg">{r["bookPage"]}</span></a></li>'
        )
    if extra_items:
        for label, pg in extra_items:
            lis.append(
                f'<li class="exp-toc-extra"><a href="#p-{pg}" data-goto-page="{pg}">'
                f'<span class="iname">{esc(label)}</span>'
                f'<span class="dots"></span>'
                f'<span class="ipg">{pg}</span></a></li>'
            )
    foot_html = f'<div class="exp-toc-note">{extra_footer}</div>' if extra_footer else ""
    h = f"""<div class="pgw exp-page exp-toc-page" data-p="{page_num}">
  <div class="exp-sheet">
    <div class="exp-toc-head">
      <div class="exp-book-run">Receitas Experimentadas</div>
      <div class="ornament"><span>❦</span></div>
      <h2 class="indextitle">{esc(section_title)}</h2>
      <div class="exp-toc-sub">{esc(subtitle)}</div>
    </div>
    <ol class="exp-toc-list">{''.join(lis)}</ol>
    {foot_html}
    <div class="exp-pgn">{page_num}</div>
  </div>
</div>"""
    txt = f"{section_title} {subtitle} " + " ".join(r["title"] + " " + r.get("author","") for r in items)
    return {"page": page_num, "html": h, "text": txt}

# --- PAGES 2-3: ÍNDICE DOCES ---
pages.append(build_toc_page(2, "ÍNDICE — DOCES", "Parte I (de Batida de Bombons a Pudim de Chocolate)", doces[:20]))
pages.append(build_toc_page(
    3, "ÍNDICE — DOCES", "Parte II (de Pudim de Côco a Torta Holandesa)", doces[20:],
    extra_footer="Nota: as páginas originais 04 (Bolo Super Fino de Fubá), 05 (Bolo de Milho Verde), 34 (Rosquinha de Leite Condensado) e 35 (Torta de Ricota) não constam na digitalização."
))

# --- PAGES 4-5: ÍNDICE SALGADOS ---
pages.append(build_toc_page(4, "ÍNDICE — SALGADOS", "Parte I (de Aletria com Camarão a Frango Rápido)", salgados[:20]))
pages.append(build_toc_page(
    5, "ÍNDICE — SALGADOS", "Parte II (de Frango Recheado a Turnedos de Filé Mignom)", salgados[20:],
    extra_items=[
        ("Dicas Culinárias", dicas_page_1),
        ("A Mãe da Criança Excepcional (Jay Arruda Piza)", poema_page),
    ]
))

# --- SECTION OPENER HELPER ---
def build_divider_page(page_num, kicker, title, count_label, theme_cls):
    h = f"""<div class="pgw exp-page exp-divider-page {theme_cls}" data-p="{page_num}">
  <div class="exp-sheet exp-divider-sheet">
    <div class="exp-div-inner">
      <div class="exp-div-kicker">{esc(kicker)}</div>
      <div class="exp-div-orn">❦</div>
      <h2 class="exp-div-title">{esc(title)}</h2>
      <div class="exp-div-rule"></div>
      <div class="exp-div-count">{esc(count_label)}</div>
    </div>
    <div class="exp-pgn">{page_num}</div>
  </div>
</div>"""
    return {"page": page_num, "html": h, "text": f"{kicker} {title} {count_label}"}

# --- RECIPE PAGE BUILDER ---
def build_recipe_page(r):
    pg = r["bookPage"]
    cat_label = "Doces" if r["category"] == "doces" else "Salgados"
    cat_cls = "exp-cat-doce" if r["category"] == "doces" else "exp-cat-salg"
    author_clean = (r.get("author") or "").strip().rstrip(".")
    author_html = f'<div class="exp-author">— {esc(author_clean)}</div>' if author_clean else ""

    # Estimate text volume to choose comfortable density class so NOTHING overflows A5!
    total_items = sum(len(s.get("items", [])) for s in r["sections"])
    total_chars = sum(len(it) for s in r["sections"] for it in s.get("items", [])) + \
                  sum(len(p) for s in r["sections"] for p in s.get("paragraphs", []))
    num_sections = len(r["sections"])
    has_ill = bool(r.get("hasIllustration"))
    score = total_items * 22 + total_chars * 0.42 + num_sections * 34 + (140 if has_ill else 0)
    if score > 920:
        dens_cls = "exp-dense-xl"
    elif score > 680:
        dens_cls = "exp-dense-lg"
    elif score > 520:
        dens_cls = "exp-dense-md"
    else:
        dens_cls = "exp-dense-sm"

    sec_html = []
    for s in r["sections"]:
        lbl = s.get("label", "")
        if s["type"] == "ingredients":
            sec_html.append(f'<div class="lbl lbl-ing">{esc(lbl)}</div>')
            # For very long ingredient lists (e.g. > 10 short items), use 2 columns if compact
            items = s.get("items", [])
            use_2col = (len(items) >= 10 and max((len(x) for x in items), default=0) <= 44 and dens_cls in ("exp-dense-lg", "exp-dense-xl"))
            wrap_cls = "exp-ing-list exp-ing-2col" if use_2col else "exp-ing-list"
            lis = "".join(f'<div class="item ing">{esc(it)}</div>' for it in items)
            sec_html.append(f'<div class="{wrap_cls}">{lis}</div>')
        else:
            sec_html.append(f'<div class="lbl lbl-prep">{esc(lbl)}</div>')
            ps = "".join(f'<p class="para prep">{esc(p)}</p>' for p in s.get("paragraphs", []))
            sec_html.append(f'<div class="exp-prep-body">{ps}</div>')

    # Original illustration or subtle faded watermark in empty space
    visual_html = ""
    if has_ill:
        ill_file = f"./assets/illus-exp/orig_{r['origPage']:02d}.png"
        visual_html = f'<div class="exp-illus-wrap"><img class="exp-illus" src="{ill_file}" alt="Ilustração original de {esc(r["title"])}" loading="lazy"></div>'
    elif dens_cls in ("exp-dense-sm", "exp-dense-md"):
        visual_html = f'<div class="exp-wm-wrap">{WATERMARK_SVG}</div>'

    h = f"""<div class="pgw exp-page {cat_cls} {dens_cls}" data-p="{pg}" id="exp-rec-{r['origPage']:02d}">
  <div class="exp-sheet">
    <div class="exp-runhead">
      <span>Receitas Experimentadas</span>
      <span class="exp-run-cat">{cat_label}</span>
    </div>
    <article class="exp-recipe">
      <div class="rhead">
        <h2 class="rtitle">{esc(r['title'])}</h2>
        {author_html}
      </div>
      <div class="exp-rbody">
        {''.join(sec_html)}
      </div>
    </article>
    {visual_html}
    <div class="exp-pgn">{pg}</div>
  </div>
</div>"""
    txt = f"{r['title']} {author_clean} {cat_label} " + " ".join(
        " ".join(s.get("items", [])) + " " + " ".join(s.get("paragraphs", []))
        for s in r["sections"]
    )
    return {"page": pg, "html": h, "text": txt}

# --- PAGE 6: SECTION OPENER DOCES ---
pages.append(build_divider_page(6, "PRIMEIRA PARTE", "Doces", "37 receitas experimentadas", "exp-div-doces"))
for r in doces:
    pages.append(build_recipe_page(r))

# --- PAGE 44: SECTION OPENER SALGADOS ---
pages.append(build_divider_page(44, "SEGUNDA PARTE", "Salgados", "40 receitas experimentadas", "exp-div-salgados"))
for r in salgados:
    pages.append(build_recipe_page(r))

# --- PAGES 85-86: DICAS CULINÁRIAS ---
def build_dicas_page(pg, subtitle, subset):
    items_html = "".join(
        f'<div class="exp-dica"><strong class="exp-dica-t">{esc(d["titulo"])}:</strong> {esc(d["texto"])}</div>'
        for d in subset
    )
    h = f"""<div class="pgw exp-page exp-dicas-page" data-p="{pg}">
  <div class="exp-sheet">
    <div class="exp-runhead"><span>Receitas Experimentadas</span><span class="exp-run-cat">Dicas</span></div>
    <div class="rhead exp-rhead-dicas">
      <h2 class="rtitle">Dicas Culinárias</h2>
      <div class="exp-author">{esc(subtitle)}</div>
    </div>
    <div class="exp-dicas-list">{items_html}</div>
    <div class="exp-pgn">{pg}</div>
  </div>
</div>"""
    txt = "Dicas Culinárias " + " ".join(d["titulo"] + " " + d["texto"] for d in subset)
    return {"page": pg, "html": h, "text": txt}

pages.append(build_dicas_page(dicas_page_1, "Parte I", dicas[:11]))
pages.append(build_dicas_page(dicas_page_2, "Parte II", dicas[11:]))

# --- PAGE 87: POEMA ---
estrofes_html = "".join(
    '<p class="exp-stanza">' + "<br>".join(esc(line) for line in st) + "</p>"
    for st in poema["estrofes"]
)
poema_html = f"""<div class="pgw exp-page exp-poema-page" data-p="{poema_page}">
  <div class="exp-sheet exp-poema-sheet">
    <div class="exp-runhead"><span>Receitas Experimentadas</span><span class="exp-run-cat">Encerramento</span></div>
    <div class="exp-poema-wrap">
      <div class="ornament"><span>❦</span></div>
      <h2 class="exp-poema-title">{esc(poema['titulo'])}</h2>
      <div class="exp-poema-author">{esc(poema['autor'])}</div>
      <div class="exp-poema-body">{estrofes_html}</div>
      <div class="exp-poema-nota">{esc(poema['nota'])}</div>
    </div>
    <div class="exp-pgn">{poema_page}</div>
  </div>
</div>"""
pages.append({"page": poema_page, "html": poema_html, "text": poema["titulo"] + " " + poema["autor"] + " " + " ".join(" ".join(s) for s in poema["estrofes"])})

# Build TOC sections for sidebar/modal index
toc_doces = [{"id": f"exp-rec-{r['origPage']:02d}", "title": r["title"], "author": (r.get("author") or "").rstrip("."), "page": r["bookPage"], "category": "doces"} for r in doces]
toc_salgados = [{"id": f"exp-rec-{r['origPage']:02d}", "title": r["title"], "author": (r.get("author") or "").rstrip("."), "page": r["bookPage"], "category": "salgados"} for r in salgados]
toc_extras = [
    {"id": "exp-dicas", "title": "Dicas Culinárias", "author": "", "page": dicas_page_1, "category": "extras"},
    {"id": "exp-poema", "title": "A Mãe da Criança Excepcional", "author": "Jay Arruda Piza", "page": poema_page, "category": "extras"},
]

exp_book = {
    "id": "receitas-experimentadas",
    "title": "Receitas Experimentadas",
    "subtitle": "Doces e Salgados · APAE 25 Anos",
    "theme": "olive",
    "pageCount": len(pages),
    "recipeCount": len(recipes),
    "tocSections": [
        {"label": "Doces (37)", "items": toc_doces},
        {"label": "Salgados (40)", "items": toc_salgados},
        {"label": "Dicas e Encerramento", "items": toc_extras},
    ],
    "pages": pages
}

with open(f"{REPO}/books/receitas-experimentadas.json", "w", encoding="utf-8") as out:
    json.dump(exp_book, out, ensure_ascii=False)

# Also build standalone printable HTML for PDF generation (Receitas_Experimentadas.pdf)
print_pages_html = "\n".join(p["html"].replace("./assets/", "../assets/") for p in pages)
print_doc = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Receitas Experimentadas — Coleção de Família</title>
<link rel="stylesheet" href="../assets/fonts.css">
<link rel="stylesheet" href="../assets/book-shared.css">
<style>
  @page {{ size: A5 portrait; margin: 0; }}
  html, body {{ margin: 0; padding: 0; background: #fffaf1; }}
  .pgw.exp-page {{
    width: 148mm; height: 210mm;
    page-break-after: always; break-after: page;
    overflow: hidden; position: relative;
  }}
  .pgw.exp-page:last-child {{ page-break-after: auto; break-after: auto; }}
</style>
</head>
<body class="print-standalone">
{print_pages_html}
</body>
</html>"""
with open(f"{REPO}/print/receitas-experimentadas.html", "w", encoding="utf-8") as out:
    out.write(print_doc)

# Build catalog.json (ready for Livro de Doces + 5 future volumes!)
catalog = {
    "collectionTitle": "Livros de Receitas",
    "collectionSubtitle": "Coleção da Família Mouta & Almeida",
    "books": [
        {
            "id": "salgados-mouta",
            "volume": "Vol. I",
            "title": "Livro de Receitas da Família Mouta",
            "subtitle": "Salgados",
            "status": "ready",
            "theme": "wine",
            "pageCount": 59,
            "recipeCount": 79,
            "badge": "Salgados",
            "description": "Receitas salgadas da família Mouta, preservadas com índice completo, dicas e ilustrações.",
            "dataUrl": "./books/salgados-mouta.json"
        },
        {
            "id": "receitas-experimentadas",
            "volume": "Vol. II",
            "title": "Receitas Experimentadas",
            "subtitle": "Doces, Salgados e Dicas",
            "status": "ready",
            "theme": "olive",
            "pageCount": len(pages),
            "recipeCount": len(recipes),
            "badge": "Doces & Salgados",
            "description": "37 doces, 40 salgados, 21 dicas culinárias e 26 ilustrações originais da edição histórica da APAE.",
            "dataUrl": "./books/receitas-experimentadas.json"
        },
        {
            "id": "doces-mouta",
            "volume": "Vol. III",
            "title": "Livro de Doces da Família Mouta",
            "subtitle": "Doces e Sobremesas",
            "status": "pending",
            "theme": "terracotta",
            "badge": "Aguardando arquivo",
            "description": "Espaço reservado na estante para o livro de doces assim que o arquivo digitalizado for enviado."
        },
        {"id": "volume-04", "volume": "Vol. IV", "title": "Próximo Volume", "subtitle": "Espaço reservado na coleção", "status": "slot", "theme": "gold"},
        {"id": "volume-05", "volume": "Vol. V", "title": "Próximo Volume", "subtitle": "Espaço reservado na coleção", "status": "slot", "theme": "gold"},
        {"id": "volume-06", "volume": "Vol. VI", "title": "Próximo Volume", "subtitle": "Espaço reservado na coleção", "status": "slot", "theme": "gold"},
        {"id": "volume-07", "volume": "Vol. VII", "title": "Próximo Volume", "subtitle": "Espaço reservado na coleção", "status": "slot", "theme": "gold"},
        {"id": "volume-08", "volume": "Vol. VIII", "title": "Próximo Volume", "subtitle": "Espaço reservado na coleção", "status": "slot", "theme": "gold"}
    ]
}
with open(f"{REPO}/books/catalog.json", "w", encoding="utf-8") as out:
    json.dump(catalog, out, ensure_ascii=False, indent=2)

print(f"Built receitas-experimentadas.json: {len(pages)} pages, {len(recipes)} recipes ({len(doces)} doces, {len(salgados)} salgados)")
print(f"Size: {os.path.getsize(f'{REPO}/books/receitas-experimentadas.json')/1024:.1f} KB")
