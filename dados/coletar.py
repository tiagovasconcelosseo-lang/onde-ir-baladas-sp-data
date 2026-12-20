#!/usr/bin/env python3
"""Coleta diaria gratuita de baladas/bares/pubs/shows de Sao Paulo.

Fonte principal: OpenStreetMap via Overpass API (sem chave, sem token/IA).
Gera ../places.json com cache local. Se todos os espelhos falharem:
- se ja existe places.json, mantem o cache anterior e sai com sucesso;
- se nao existe, grava a lista curada de reserva (18 lugares).
Nao inventa open bar nem festa do dia: Open Bar so entra se a fonte disser.
Uso: python3 dados/coletar.py
"""
import json, os, re, sys, unicodedata, urllib.parse, urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "places.json")
# Caixa da cidade de Sao Paulo (sul,oeste,norte,leste)
BBOX = "-23.75,-46.85,-23.35,-46.35"
# Area oficial do municipio de Sao Paulo (admin_level 8), nao caixa:
# caixa pegava Sao Bernardo, Osasco etc.
QUERY = """[out:json][timeout:90];
area["name"="São Paulo"]["admin_level"="8"]->.sp;
(
 nwr["amenity"="nightclub"]["name"](area.sp);
 nwr["amenity"="bar"]["name"](area.sp);
 nwr["amenity"="pub"]["name"](area.sp);
 nwr["amenity"="music_venue"]["name"](area.sp);
 nwr["amenity"="events_venue"]["name"](area.sp);
);
out center tags;"""
MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
CAT = {"nightclub": "Balada", "bar": "Bar", "pub": "Pub",
       "music_venue": "Show", "events_venue": "Show"}
CAT_ORDER = {"Balada": 0, "Show": 1, "Bar": 2, "Pub": 3}
# Teto por categoria p/ feed leve (balada/show entram quase todas; bar/pub sao milhares)
CAP = {"Balada": 220, "Show": 120, "Bar": 220, "Pub": 120}
FALLBACK = [
    ("D-Edge", "Balada", "Barra Funda"), ("Audio", "Show", "Barra Funda"),
    ("Espaço Unimed", "Show", "Barra Funda"), ("Villa Country", "Balada", "Água Branca"),
    ("The Week", "Balada", "Lapa"), ("Club Jerome", "Balada", "Consolação"),
    ("Lions Nightclub", "Balada", "Consolação"), ("Cine Joia", "Show", "Liberdade"),
    ("Bourbon Street", "Show", "Moema"), ("Blue Note São Paulo", "Show", "Consolação"),
    ("Casa Natura Musical", "Show", "Pinheiros"), ("Beco 203", "Balada", "Pinheiros"),
    ("Bar Brahma", "Bar", "Centro"), ("Alberta #3", "Bar", "Centro"),
    ("Tokyo", "Bar", "Centro"), ("Madame", "Balada", "Bela Vista"),
    ("Astor", "Bar", "Vila Madalena"), ("Veloso", "Bar", "Vila Mariana"),
]
# IDs estaveis da previa p/ nao perder like/seguir/favorito ja salvos
CURATED_ID = {re.sub(r"\W", "", unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower()): f"r{i}"
              for i, (n, _, _) in enumerate(FALLBACK)}

def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()

def fetch():
    data = urllib.parse.urlencode({"data": QUERY}).encode()
    last = None
    for url in MIRRORS:
        try:
            req = urllib.request.Request(url, data=data, headers={
                "User-Agent": "OndeIrBaladasSP/1.0 (coleta diaria gratuita; contato tiago.celos@icloud.com)",
                "Content-Type": "application/x-www-form-urlencoded"})
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read()
            doc = json.loads(raw.decode("utf-8"))
            if doc.get("elements"):
                return doc, url
            last = f"{url}: sem elementos"
        except Exception as e:  # timeout, HTTP, JSON invalido (espelho fora do ar)
            last = f"{url}: {type(e).__name__} {e}"
        print("espelho falhou:", last, file=sys.stderr)
    raise RuntimeError(last or "sem espelhos")

def parse(doc):
    places, seen = [], {}
    for el in doc.get("elements", []):
        t = el.get("tags") or {}
        name = (t.get("name") or "").strip()
        kind = t.get("amenity") or t.get("leisure") or ""
        cat = CAT.get(kind)
        if not name or not cat:
            continue
        if any(k in t for k in ("disused:amenity", "abandoned:amenity")):
            continue
        if t.get("opening_hours", "").strip().lower() in ("closed", "off"):
            continue
        if re.search(r"escola|ballet|academia de dan|estudio de dan|centro de dan", norm(name)):
            continue  # escola de danca nao e balada
        # Open Bar so se a propria fonte marcar (nunca inventado)
        desc = " ".join(str(t.get(k, "")) for k in ("description", "note", "cuisine")).lower()
        if "open bar" in desc or "open-bar" in desc:
            cat = "Open Bar"
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        hood = (t.get("addr:suburb") or t.get("addr:neighbourhood")
                or t.get("addr:district") or t.get("addr:quarter") or "").strip()
        street = " ".join(x for x in [t.get("addr:street", ""), t.get("addr:housenumber", "")] if x).strip()
        score = (3 if t.get("website") or t.get("contact:website") else 0) \
            + (2 if t.get("opening_hours") else 0) + (2 if hood else 0) \
            + (1 if street else 0) + (1 if t.get("phone") or t.get("contact:phone") else 0) \
            + (1 if t.get("contact:instagram") else 0)
        p = {"id": CURATED_ID.get(re.sub(r"\W", "", norm(name))) or f"osm-{el.get('type')}-{el.get('id')}",
             "name": name, "cat": cat, "hood": hood or "São Paulo",
             "address": street, "hours": (t.get("opening_hours") or "").strip(),
             "lat": round(lat, 5) if lat else None, "lon": round(lon, 5) if lon else None,
             "_score": score}
        # Dedupe: mesmo nome normalizado a ~300m, ou mesmo nome+bairro
        key = (norm(name), round(lat, 3) if lat else hood.lower(),
               round(lon, 3) if lon else "")
        key2 = (norm(name), norm(hood))
        old = seen.get(key) or seen.get(key2)
        if old is not None:
            if p["_score"] > old["_score"]:
                places[places.index(old)] = p
                seen[key] = seen[key2] = p
            continue
        seen[key] = seen[key2] = p
        places.append(p)
    # Casas famosas curadas entram sempre (OSM nem sempre classifica);
    # dedupe pelo nome normalizado, ficha da fonte vence se ja existir.
    have = {norm(p["name"]) for p in places}
    for i, (n, c, h) in enumerate(FALLBACK):
        if norm(n) not in have:
            places.append({"id": f"r{i}", "name": n, "cat": c, "hood": h,
                           "address": "", "hours": "", "lat": None, "lon": None, "_score": 9})
    # Baladas/shows primeiro; dentro da categoria, ficha mais completa primeiro
    places.sort(key=lambda p: (CAT_ORDER.get(p["cat"], 0) if p["cat"] != "Open Bar" else -1,
                               -p["_score"], norm(p["name"])))
    capped, counts = [], {}
    for p in places:
        cap = CAP.get(p["cat"], 60)
        if counts.get(p["cat"], 0) >= cap:
            continue
        counts[p["cat"]] = counts.get(p["cat"], 0) + 1
        capped.append(p)
    for p in capped:
        p.pop("_score", None)
    return capped, counts, len(places)

def write(places, source, note=""):
    doc = {"app": "Onde Ir: Baladas SP", "city": "São Paulo",
           "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "source": source,
           "attribution": "© OpenStreetMap contributors (ODbL) — openstreetmap.org/copyright",
           "note": note or "Lugares da fonte, sem nota inventada. Open bar/festa do dia so entra se a fonte confirmar.",
           "count": len(places), "places": places}
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    os.replace(tmp, OUT)
    return doc

def main():
    try:
        doc, mirror = fetch()
    except Exception as e:
        print("coleta falhou em todos os espelhos:", e, file=sys.stderr)
        if os.path.exists(OUT):
            print("mantendo cache anterior:", OUT)
            return 0
        places = [{"id": f"r{i}", "name": n, "cat": c, "hood": h, "address": "",
                   "hours": "", "lat": None, "lon": None} for i, (n, c, h) in enumerate(FALLBACK)]
        write(places, "lista curada de reserva (coleta indisponivel)")
        print(f"reserva gravada: {len(places)} lugares")
        return 0
    places, counts, total = parse(doc)
    if len(places) < 18:  # coleta estranha: nao troca cache bom por lista vazia
        print(f"coleta retornou so {len(places)}; mantendo cache/reserva", file=sys.stderr)
        if os.path.exists(OUT):
            return 0
        places = [{"id": f"r{i}", "name": n, "cat": c, "hood": h, "address": "",
                   "hours": "", "lat": None, "lon": None} for i, (n, c, h) in enumerate(FALLBACK)]
        write(places, "lista curada de reserva (coleta insuficiente)")
        return 0
    write(places, f"OpenStreetMap via Overpass ({mirror})")
    print(f"OK: {len(places)} lugares no feed (de {total} unicos na fonte) por categoria: {counts}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
