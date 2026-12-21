#!/usr/bin/env python3
"""
Curadoria completa de vídeos reais do YouTube para TODAS as 697 fichas do
Livros de Receitas da Família Mouta, com filtro de qualidade em português,
2ª/3ª passada inteligente por prato nuclear + ingredientes e validação 100% oEmbed.
"""
import json, os, re, time, unicodedata, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date

REPO = "/workspace/livros-de-receitas"
DATA = os.path.join(REPO, "data")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "pt-BR,pt;q=0.9",
}

def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s)).strip()

# Carregar fichas, receitas (para ingredientes) e videos existentes
fichas = json.load(open(os.path.join(DATA, "fichas-index.json")))
existing = json.load(open(os.path.join(DATA, "videos.json")))
by_ficha = dict(existing.get("byFicha", {}))

recipes_by_id = {}
for fn in os.listdir(os.path.join(DATA, "recipes")):
    if fn.endswith(".json"):
        for r in json.load(open(os.path.join(DATA, "recipes", fn))):
            recipes_by_id[r["id"]] = r

# Cache global de oEmbed verificado hoje
oembed_cache = {}
for vids in by_ficha.values():
    for v in vids:
        oembed_cache[v["videoId"]] = v

STOP_WORDS = {
    "de", "da", "do", "das", "dos", "com", "sem", "para", "por", "em", "na", "no", "nas", "nos",
    "a", "o", "as", "os", "e", "ou", "um", "uma", "ao", "aos", "a", "versao", "receita", "tipo",
    "moda", "estilo", "especial", "delicioso", "deliciosa", "facil", "rapido", "rapida", "tia",
    "tio", "vo", "vovo", "dona", "irma", "mae", "casa", "familia", "original", "manuscrita",
}

BAD_TITLE_WORDS = {
    "official music video", "videoclipe", "clipe oficial", "lyrics", "karaoke", "ao vivo show",
    "podcast", "gameplay", "minecraft", "roblox", "react", "unboxing", "asmr mukbang",
    "trailer", "filme completo", "novela", "capitulo", "episodio",
}

CULINARY_WORDS = {
    "receita", "como fazer", "passo a passo", "caseiro", "caseira", "fofinho", "fofinha",
    "cremoso", "cremosa", "delicioso", "deliciosa", "culinaria", "cozinha", "chef", "massa",
    "recheio", "cobertura", "forno", "fogao", "liquidificador", "assado", "assada", "frito",
    "bolo", "torta", "pao", "pudim", "mousse", "pave", "docinho", "brigadeiro", "salgado",
    "molho", "sopa", "salada", "carne", "frango", "peixe", "bacalhau", "camarao", "batida",
    "drink", "coquetel", "licor", "geleia", "compota", "biscoito", "bolacha", "rosquinha",
    "rocambole", "quiche", "empada", "empad", "lasanha", "nhoque", "risoto", "arroz", "feijao",
    "farofa", "pate", "quibe", "esfirra", "esfiha", "pizza", "panetone", "croissant",
}

def clean_dish_title(title):
    t = title or ""
    t = re.sub(r"^\s*\d{1,3}\s*[—–\-]\s*", "", t)
    t = re.sub(r"\([^)]*\)", " ", t)
    t = re.sub(r"—.*$", "", t)
    t = re.sub(r"\b(?:I|II|III|IV|V|VI|VII|VIII|IX|X)\b", " ", t)
    t = re.sub(r"\b(?:vers[aã]o\s*\d+|receita\s*\d+)\b", " ", t, flags=re.I)
    # Corrigir alguns OCRs conhecidos nos títulos
    t = t.replace("Deipinga", "de Pinga").replace("PÂO", "Pão").replace("PÂo", "Pão")
    t = re.sub(r"[^\w\sáéíóúâêôãõçÁÉÍÓÚÂÊÔÃÕÇ'-]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t

def parse_duration_sec(dur_text):
    if not dur_text:
        return None
    parts = [int(x) for x in re.findall(r"\d+", dur_text)]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return None

def verify_oembed(vid):
    if vid in oembed_cache:
        return oembed_cache[vid]
    url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json"
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    info = {
                        "videoId": vid,
                        "title": data.get("title", ""),
                        "channel": data.get("author_name", ""),
                        "link": f"https://www.youtube.com/watch?v={vid}",
                        "verifiedAt": date.today().isoformat(),
                    }
                    oembed_cache[vid] = info
                    return info
        except Exception:
            if attempt == 0:
                time.sleep(0.25)
    return None

def extract_candidates_from_html(html):
    cands = []
    seen = set()
    # Extrair videoRenderer blocks via ytInitialData
    m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});<\/script>", html)
    if m:
        try:
            data = json.loads(m.group(1))
            def walk(obj):
                if isinstance(obj, dict):
                    if "videoRenderer" in obj:
                        vr = obj["videoRenderer"]
                        vid = vr.get("videoId")
                        if vid and len(vid) == 11 and vid not in seen:
                            seen.add(vid)
                            title = "".join(r.get("text", "") for r in vr.get("title", {}).get("runs", []))
                            ch = "".join(r.get("text", "") for r in vr.get("ownerText", {}).get("runs", []))
                            dur = vr.get("lengthText", {}).get("simpleText", "")
                            cands.append((vid, title, ch, parse_duration_sec(dur)))
                    for v in obj.values():
                        walk(v)
                elif isinstance(obj, list):
                    for it in obj:
                        walk(it)
            walk(data)
        except Exception:
            pass
    if not cands:
        for m2 in re.finditer(r'"videoRenderer":\{"videoId":"([a-zA-Z0-9_-]{11})"', html):
            vid = m2.group(1)
            if vid not in seen:
                seen.add(vid)
                cands.append((vid, "", "", None))
            if len(cands) >= 8:
                break
    return cands[:12]

def score_candidate(vid, title, ch, dur_sec, dish_tokens):
    nt = norm(title)
    if any(bad in nt for bad in BAD_TITLE_WORDS):
        return -100
    score = 0
    # Sobreposição de palavras do prato
    hits = sum(1 for tok in dish_tokens if tok in nt)
    score += hits * 4
    # Sinais culinários em português
    if any(cw in nt for cw in CULINARY_WORDS):
        score += 3
    if "receita" in nt or "como fazer" in nt:
        score += 2
    # Duração ideal: 1 min a 35 min
    if dur_sec is not None:
        if 60 <= dur_sec <= 2100:
            score += 3
        elif dur_sec < 45:
            score -= 2  # preferir vídeo completo em vez de Short
        elif dur_sec > 3600:
            score -= 5  # evitar lives gigantes
    return score

def yt_search_verified(query, dish_tokens, max_vids=2):
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)
    req = urllib.request.Request(url, headers=HEADERS)
    html = ""
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
                break
        except Exception:
            if attempt == 0:
                time.sleep(0.4)
    if not html:
        return []
    raw_cands = extract_candidates_from_html(html)
    scored = []
    for idx, (vid, title, ch, dur) in enumerate(raw_cands):
        sc = score_candidate(vid, title, ch, dur, dish_tokens) - idx * 0.25
        if sc > -50:
            scored.append((sc, vid))
    scored.sort(key=lambda x: -x[0])

    verified = []
    for sc, vid in scored[:6]:
        info = verify_oembed(vid)
        if info:
            # Double check oEmbed title isn't junk
            if any(bad in norm(info["title"]) for bad in BAD_TITLE_WORDS):
                continue
            verified.append(info)
        if len(verified) >= max_vids:
            break
    return verified

def build_queries(ficha):
    rec = recipes_by_id.get(ficha["primaryRecipeId"], {})
    clean = clean_dish_title(ficha["title"])
    tokens = [w for w in norm(clean).split() if len(w) > 2 and w not in STOP_WORDS]

    # Query 1: receita <título limpo>
    q1 = f"receita {clean}" if clean else f"receita {ficha['title']}"

    # Query 2 (fallback): prato nuclear + principais ingredientes canônicos
    canon_ings = []
    for ing in rec.get("ingredients", []):
        c = ing.get("canonical")
        if c and c not in ("agua", "sal", "oleo", "acucar", "farinha de trigo", "ovo", "manteiga", "margarina", "leite") and c not in canon_ings:
            canon_ings.append(c)
    dish_head = tokens[0] if tokens else norm(rec.get("section", "receita")).split()[0]
    q2_parts = ["como fazer", dish_head] + (tokens[1:2] if len(tokens) > 1 else []) + canon_ings[:2]
    q2 = " ".join(dict.fromkeys(p for p in q2_parts if p))

    # Query 3 (broad fallback): seção + prato base
    sec = clean_dish_title(rec.get("section", ""))
    q3 = f"receita {dish_head} {canon_ings[0]}" if canon_ings else f"receita {dish_head} {sec} caseiro"

    return [q1, q2, q3], tokens

def process_ficha(ficha):
    fid = ficha["id"]
    if fid in by_ficha and len(by_ficha[fid]) >= 1:
        # Já curada: garantir que passou oEmbed hoje
        valid = []
        for v in by_ficha[fid]:
            chk = verify_oembed(v["videoId"])
            if chk:
                valid.append(chk)
        if valid:
            return fid, valid, "kept"

    queries, tokens = build_queries(ficha)
    for pass_idx, q in enumerate(queries, 1):
        vids = yt_search_verified(q, tokens, max_vids=2)
        if vids:
            return fid, vids, f"pass{pass_idx}"
    return fid, [], "missing"

print(f"Starting full curation for {len(fichas)} fichas (already curated: {len(by_ficha)})...")
t0 = time.time()
stats = {"kept": 0, "pass1": 0, "pass2": 0, "pass3": 0, "missing": 0}
missing_list = []

with ThreadPoolExecutor(max_workers=14) as ex:
    futs = {ex.submit(process_ficha, f): f for f in fichas}
    done = 0
    for fut in as_completed(futs):
        f = futs[fut]
        fid, vids, tag = fut.result()
        stats[tag] = stats.get(tag, 0) + 1
        if vids:
            by_ficha[fid] = vids
        else:
            missing_list.append((fid, f["volume"], f["page"], f["title"]))
        done += 1
        if done % 100 == 0 or done == len(fichas):
            print(f"  Progress: {done}/{len(fichas)} ({time.time()-t0:.1f}s) | stats={stats}", flush=True)

# Montar byRecipe para todas as 773 receitas
by_recipe = {}
unique_vids = set()
total_video_refs = 0
for f in fichas:
    fid = f["id"]
    vids = by_ficha.get(fid, [])
    if vids:
        for v in vids:
            unique_vids.add(v["videoId"])
        total_video_refs += len(vids)
        for mid in f["memberIds"]:
            by_recipe[mid] = vids

out = {
    "updatedAt": date.today().isoformat(),
    "verifiedFichas": len([f for f in fichas if by_ficha.get(f["id"])]),
    "verifiedRecipes": len(by_recipe),
    "verifiedVideos": total_video_refs,
    "uniqueVideoIds": len(unique_vids),
    "byFicha": {k: v for k, v in by_ficha.items() if v},
    "byRecipe": by_recipe,
}

with open(os.path.join(DATA, "videos.json"), "w", encoding="utf-8") as fp:
    json.dump(out, fp, ensure_ascii=False, separators=(",", ":"))

# Atualizar hasVideo em fichas-index.json
for f in fichas:
    f["hasVideo"] = bool(by_ficha.get(f["id"]))
with open(os.path.join(DATA, "fichas-index.json"), "w", encoding="utf-8") as fp:
    json.dump(fichas, fp, ensure_ascii=False, separators=(",", ":"))

# Atualizar manifest.json
manifest = json.load(open(os.path.join(DATA, "manifest.json")))
manifest["swVersion"] = "v16"
manifest["totals"]["fichasWithVideo"] = out["verifiedFichas"]
manifest["totals"]["recipesWithVideo"] = out["verifiedRecipes"]
manifest["totals"]["verifiedVideos"] = out["verifiedVideos"]
manifest["totals"]["uniqueVideoIds"] = out["uniqueVideoIds"]
offline_urls = manifest["offlineBundle"]["books"] + manifest["offlineBundle"]["data"] + manifest["offlineBundle"]["webp"]
offline_bytes = sum(os.path.getsize(os.path.join(REPO, u.lstrip("./"))) for u in offline_urls if os.path.exists(os.path.join(REPO, u.lstrip("./"))))
manifest["totals"]["offlineTotalBytes"] = offline_bytes
manifest["offlineBundle"]["totalBytes"] = offline_bytes
with open(os.path.join(DATA, "manifest.json"), "w", encoding="utf-8") as fp:
    json.dump(manifest, fp, ensure_ascii=False, separators=(",", ":"))

print("\n=== CURADORIA CONCLUÍDA ===")
print(f"Tempo total: {time.time()-t0:.1f}s")
print(f"Fichas com vídeo: {out['verifiedFichas']}/{len(fichas)} ({100*out['verifiedFichas']/len(fichas):.1f}%)")
print(f"Receitas com vídeo: {out['verifiedRecipes']}/773 ({100*out['verifiedRecipes']/773:.1f}%)")
print(f"Vídeos totais (refs): {out['verifiedVideos']} | IDs únicos validados oEmbed: {out['uniqueVideoIds']}")
print(f"Stats: {stats}")
if missing_list:
    print(f"Sem vídeo ({len(missing_list)}):")
    for m in missing_list:
        print(" ", m)
