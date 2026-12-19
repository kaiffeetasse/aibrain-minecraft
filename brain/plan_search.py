"""Find a matching schematic on several sites, rate the candidates, import the best and let B12 show it."""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import blueprints  # noqa: E402
import planner  # noqa: E402

BAUWUNSCH = re.compile(
    r"^\s*(?:bitte\s+|please\s+)?(?:(?:kannst|könntest|can|could|would)\s+(?:du|you)\s+|you\s+)?"
    r"(?:bau(?:e|st|en)?|errichte(?:st)?|erstelle(?:st)?|build|construct|make|create)\b", re.I)

STOPWORDS = {"ein", "eine", "einen", "einem", "der", "die", "das", "den", "dem", "mir", "uns", "ich", "wir",
             "bitte", "mal", "für", "fuer", "mit", "und", "von", "aus", "auf", "bei", "im", "in", "am", "an",
             "a", "an", "the", "me", "us", "my", "our", "please", "for", "with", "and", "of", "from", "to", "in",
             "build", "bau", "baue", "construct", "make", "create", "minecraft"}

WOERTER = {
    "mehrstöckig": "two story", "mehrstoeckig": "two story", "mehrstöckiges": "two story",
    "mehrstoeckiges": "two story", "etagen": "floor story", "etage": "floor story", "stockwerke": "story",
    "stockwerk": "story", "haus": "house", "häuser": "house", "huette": "hut", "hütte": "hut",
    "schloss": "castle", "burg": "castle", "turm": "tower", "brücke": "bridge", "bruecke": "bridge",
    "farm": "farm", "farmen": "farm", "eisenfarm": "iron farm", "goldfarm": "gold farm",
    "zuckerrohrfarm": "sugar cane farm", "zuckerrohr": "sugar cane", "weizenfarm": "wheat farm",
    "weizen": "wheat", "automatisch": "automatic", "automatische": "automatic", "automatischen": "automatic",
    "mittelalter": "medieval", "mittelalterlich": "medieval", "mittelalterliches": "medieval",
    "mittelalterliche": "medieval",
    "modern": "modern", "modernes": "modern", "japanisch": "japanese", "japanisches": "japanese",
    "gross": "large", "groß": "large", "grosses": "large", "großes": "large", "klein": "small",
    "kleines": "small", "riesig": "huge", "riesiges": "huge", "untergrund": "underground",
    "baumhaus": "treehouse", "villa": "mansion", "stadt": "town", "statue": "statue",
    "schiff": "ship", "boot": "ship", "museum": "museum", "tempel": "temple", "scheune": "barn",
    "stall": "barn", "tier": "animal", "tiere": "animal", "mob": "mob", "xp": "xp", "diamant": "diamond",
    "holz": "wood", "stein": "stone", "hafen": "harbor", "leuchtturm": "lighthouse",
}


# "make me a door" will ein Teil aus der Werkbank. Bei diesen Woertern zaehlt es nur mit einem Bauwerk dahinter.
MACHEN = re.compile(r"\b(?:make|create|erstelle(?:st|n)?)\b", re.I)
BAUWERK = re.compile(r"house|home|castle|tower|bridge|farm|\bhut\b|barn|ship|statue|temple|\bwall|\bbase\b|village|town|"
                     r"mansion|cottage|cabin|garden|harbou?r|museum|lighthouse|portal|building|haus|häuser|hütte|schloss|burg|"
                     r"turm|brücke|mauer|dorf|stadt|scheune|stall|tempel|schiff|garten|hafen|gebäude", re.I)


def ist_bauwunsch(text: str) -> bool:
    value = text or ""
    if MACHEN.search(value) and not BAUWERK.search(value):
        return False
    if BAUWUNSCH.match(value):
        return True
    return bool(re.match(
        r"^\s*(?:bitte\s+|please\s+)?(?:(?:kannst|könntest|can|could|would)\s+(?:du|you)\s+|you\s+).*"
        r"\b(?:bauen|errichten|erstellen|build|construct|make|create)\b", value, re.I))


def _translate(text: str) -> str:
    words = []
    for word in re.split(r"\s+", text.strip()):
        clean = word.strip(" ,.!?;:\"'").lower()
        if clean in WOERTER:
            words.extend(WOERTER[clean].split())
        elif clean in ("2", "zwei", "two") and ("etag" in text.lower() or "stock" in text.lower() or "story" in text.lower()):
            words.extend(["two", "story"])
        else:
            words.append(word)
    result = " ".join(words)
    result = re.sub(r"\b2\s+etagen\b", "two story", result, flags=re.I)
    result = re.sub(r"\bmehrstöckig\w*\b", "two story", result, flags=re.I)
    return " ".join(result.split())


def _base_request(text: str) -> dict:
    raw = " ".join((text or "").split())
    url_match = re.search(r"https?://\S+", raw)
    if url_match:
        return {"queries": [], "url": url_match.group(0).rstrip(".,)"), "typ": "", "stil": "", "groesse": "",
                "frage": "", "wish": raw}
    cleaned = BAUWUNSCH.sub("", raw).strip(" .!?")
    cleaned = re.sub(r"^(?:(?:kannst|könntest|can|could|would)\s+(?:du|you)\s+|you\s+)", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\s+\b(?:bauen|errichten|erstellen|build|construct|make|create)\b\s*$", "",
                     cleaned, flags=re.I).strip(" .!?")
    cleaned = re.sub(r"^(?:mir|uns|me|us|for me|for us)\s+", "", cleaned, flags=re.I)
    cleaned = re.sub(r"^(?:ein|eine|einen|einem|a|an|the|some|etwas|was|irgendwas|something|anything)(?:\s+|$)",
                     "", cleaned, flags=re.I).strip(" .!?")
    translated = _translate(cleaned) if cleaned else ""
    translated = re.sub(r"^(?:ein|eine|einen|a|an|the|some)\s+", "", translated, flags=re.I).strip()
    lower = raw.lower()
    typ = next((word for word in ("house", "haus", "hütte", "huette", "hut", "castle", "schloss", "tower", "turm",
                                  "farm", "bridge", "brücke", "statue", "temple", "ship", "mansion", "villa",
                                  "treehouse", "barn", "scheune", "museum", "lighthouse")
                if word in lower), "")
    typ = WOERTER.get(typ, typ)
    style = next((word for word in ("medieval", "mittelalter", "modern", "japanese", "japanisch", "fantasy",
                                    "gothic", "viking", "rustic", "desert", "wüste", "woest", "snow", "schnee",
                                    "underwater", "unterwasser", "underground", "untergrund")
                  if word in lower), "")
    style = WOERTER.get(style, style)
    size = "small" if re.search(r"\b(?:klein\w*|small)\b", lower) else (
        "large" if re.search(r"\b(?:gro(?:ß|ss)\w*|riesig\w*|large|big|huge|giant)\b", lower) else "")
    if not translated or translated.lower() in ("house", "haus", "farm") and len(raw.split()) > 3:
        pass
    vague = not translated or len(translated) < 2 or translated.lower() in ("etwas", "something", "irgendwas")
    frage = ""
    if vague:
        frage = "What exactly should I build? Tell me e.g. a style, size or type (\"medieval house\", \"sugar cane farm\")."
    query = translated or cleaned
    if "two story" in query.lower() or "multi story" in query.lower():
        query = query if "house" in query.lower() else query + " house"
    return {"queries": [] if vague else [query], "typ": typ, "stil": style, "groesse": size, "frage": frage,
            "wish": raw, "translated": query}


def _extract_json(text: str):
    if not text:
        return None
    try:
        start, end = text.index("{"), text.rindex("}")
        value = json.loads(text[start:end + 1])
        return value if isinstance(value, dict) else None
    except (ValueError, AttributeError):
        return None


def _ask(llm, system: str, user: str) -> dict | None:
    if llm is None:
        if not planner.bereit():
            return None
        try:
            answer = planner.freie_frage(system, user, 450)
        except Exception as error:  # network is never allowed to break a chat answer
            print(f"[plans] model: {error}", file=sys.stderr, flush=True)
            return None
    else:
        try:
            answer = llm(system, user)
        except Exception as error:
            print(f"[plans] model: {error}", file=sys.stderr, flush=True)
            return None
    return _extract_json(answer)


ANALYSE_SYSTEM = """You prepare a search for Minecraft 1.21.1 schematics. Return only JSON:
{"queries":["english search phrases, at most 3"],"typ":"house|farm|castle|tower|bridge|decoration|redstone|other or empty",
 "stil":"medieval|modern|japanese|fantasy|... or empty","groesse":"small|medium|large or empty","frage":""}
Use short English search terms that fit schematic sites (e.g. "two story medieval house", "automatic sugar cane farm").
If the wish is too vague to search (e.g. "build something"), return queries: [] and one short clarification question in
the player's language in frage. Never invent concrete requirements."""

SCORE_SYSTEM = """You rate Minecraft schematic search results for a survival bot on 1.21.1.
Return only JSON: {"scores":[{"id":"source:id","score":0.0-10.0,"reason":"short"}],
"choice":"source:id or empty","frage":""}
Rate on: match to the wish (title/tags/blocks/style), size and buildability (dimensions <= 64, at most 15000 blocks,
vanilla blocks only, no water/farmland/redstone/crops that the bot cannot place), version compatibility and popularity.
Pick the best usable candidate in choice. Set frage only when the wish is truly impossible to judge without one detail
from the player; otherwise keep it empty."""


def analysiere(text: str, llm=None) -> dict:
    base = _base_request(text)
    if base.get("url"):
        return base
    answer = _ask(llm, ANALYSE_SYSTEM, f"Wish: {text}")
    if answer:
        queries = answer.get("queries")
        if isinstance(queries, list):
            clean = [str(q).strip()[:80] for q in queries if isinstance(q, str) and q.strip()][:3]
            if clean:
                base["queries"] = list(dict.fromkeys(clean + base["queries"]))
                base["frage"] = ""
        for key in ("typ", "stil", "groesse"):
            value = answer.get(key)
            if isinstance(value, str) and value.strip():
                base[key] = value.strip()[:40]
        frage = answer.get("frage")
        if not base["queries"] and isinstance(frage, str) and frage.strip():
            base["frage"] = frage.strip()[:300]
    return base


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9äöüß]+", (text or "").lower())
    return list(dict.fromkeys(w for w in words if len(w) > 1 and w not in STOPWORDS))


def _score_one(candidate: dict, criteria: dict) -> tuple[float, dict, list[str]]:
    title = str(candidate.get("title") or "")
    tags = " ".join(str(tag) for tag in candidate.get("tags") or [])
    top = " ".join(str(block) for block in candidate.get("top_blocks") or [])
    desc = str(candidate.get("description") or "")
    haystack = " ".join((title, tags, top, desc, candidate.get("author") or "")).lower()
    want = " ".join(criteria.get("queries") or []) + " " + str(criteria.get("wish") or "")
    if criteria.get("translated"):
        want += " " + criteria["translated"]
    tokens = _tokens(want)
    if tokens:
        matched = sum(1.0 if token in haystack else 0.0 for token in tokens)
        title_hits = sum(1.0 for token in tokens if token in title.lower())
        relevance = min(35.0, 25.0 * matched / len(tokens) + min(10.0, 5.0 * title_hits / max(1, len(tokens))))
    else:
        relevance = 0.0
    kinds = [k for k in ("house", "haus", "hütte", "huette", "castle", "schloss", "tower", "turm", "farm",
                         "bridge", "brücke", "statue", "temple", "ship", "mansion", "villa", "treehouse",
                         "barn", "scheune", "museum", "lighthouse", "medieval", "mittelalter", "modern",
                         "japanese", "japanisch", "fantasy", "gothic") if k in want.lower()]
    type_hits = sum(1 for k in kinds if k in haystack)
    type_score = min(15.0, 15.0 * type_hits / max(1, len(kinds))) if kinds else 7.5
    style_want = [k for k in (criteria.get("stil"),) if k]
    style_score = 10.0 if not style_want else (10.0 if any(k in haystack for k in style_want) else 2.0)
    dims = candidate.get("dimensions") or (0, 0, 0)
    width, height, length = (list(dims) + [0, 0, 0])[:3]
    blocks = int(candidate.get("blocks") or 0)
    size_notes = []
    if width > blueprints.MAX_DIM or height > blueprints.MAX_DIM or length > blueprints.MAX_DIM:
        size_score = 0.0
        size_notes.append("too large for the builder")
    elif blocks > blueprints.MAX_BLOCKS:
        size_score = 0.0
        size_notes.append("too many blocks")
    elif blocks <= 0:
        size_score = 7.0
    elif blocks <= 3000:
        size_score = 15.0
    elif blocks <= 8000:
        size_score = 12.0
    else:
        size_score = 6.0
    mods = candidate.get("required_mods") or []
    min_version = str(candidate.get("min_version") or "")
    if mods:
        version_score = 0.0
        size_notes.append("needs mods: " + ", ".join(map(str, mods))[:40])
    elif min_version:
        try:
            parts = tuple(int(x) for x in re.findall(r"\d+", min_version)[:3])
            version_score = 10.0 if parts <= (1, 21, 1) else 3.0
        except ValueError:
            version_score = 8.0
    else:
        version_score = 8.0
    downloads = int(candidate.get("downloads") or 0)
    popularity = min(5.0, math.log10(downloads + 1) * 1.2)
    bad = []
    for block in candidate.get("top_blocks") or []:
        name = str(block).removeprefix("minecraft:").split("[")[0]
        if name in blueprints.FORBIDDEN:
            bad.append(name)
        elif name in blueprints.UNBUILDABLE or name.endswith(blueprints.UNBUILDABLE_SUFFIXES) or name.startswith("potted_"):
            bad.append(name)
    if bad:
        size_notes.append("may need special blocks: " + ", ".join(sorted(set(bad))[:4]))
    build_score = 10.0 if not bad else max(0.0, 10.0 - 3.0 * len(set(bad)))
    if any(name in blueprints.FORBIDDEN for name in bad):
        build_score = 0.0
    total = max(0.0, min(100.0, relevance + type_score + style_score + size_score + version_score + popularity + build_score))
    breakdown = {"relevance": round(relevance, 1), "type": round(type_score, 1), "style": round(style_score, 1),
                 "size": round(size_score, 1), "version": round(version_score, 1),
                 "popularity": round(popularity, 1), "buildable": round(build_score, 1)}
    return total, breakdown, size_notes


def bewerte(candidates: list[dict], criteria: dict, llm=None) -> tuple[list[dict], str]:
    rated = []
    for candidate in candidates:
        key = f"{candidate.get('source')}:{candidate.get('id')}"
        base, breakdown, notes = _score_one(candidate, criteria)
        item = dict(candidate)
        item.update(id_key=key, base_score=round(base, 1), score=round(base, 1), breakdown=breakdown, notes=notes)
        rated.append(item)
    answer = None
    top = sorted(rated, key=lambda item: item["score"], reverse=True)[:8]
    if top:
        payload = {
            "wish": criteria.get("wish", ""),
            "queries": criteria.get("queries", []),
            "typ": criteria.get("typ", ""), "stil": criteria.get("stil", ""), "groesse": criteria.get("groesse", ""),
            "candidates": [{
                "id": item["id_key"], "source": item["source"], "title": item["title"], "author": item["author"],
                "dimensions": item.get("dimensions"), "blocks": item.get("blocks"),
                "downloads": item.get("downloads"), "tags": item.get("tags", [])[:12],
                "top_blocks": item.get("top_blocks", [])[:12], "base_score": item["base_score"],
                "notes": item["notes"],
            } for item in top],
        }
        answer = _ask(llm, SCORE_SYSTEM, json.dumps(payload, ensure_ascii=False))
    frage = ""
    if answer:
        by_id = {item["id_key"]: item for item in rated}
        scores = answer.get("scores")
        if isinstance(scores, list):
            for row in scores:
                if not isinstance(row, dict):
                    continue
                item = by_id.get(str(row.get("id") or ""))
                if item is None:
                    continue
                try:
                    value = float(row.get("score"))
                except (TypeError, ValueError):
                    continue
                item["llm_score"] = round(max(0.0, min(10.0, value)), 2)
                item["llm_reason"] = str(row.get("reason") or "")[:160]
                item["score"] = round(0.45 * item["base_score"] + 0.55 * item["llm_score"] * 10.0, 1)
        choice = str(answer.get("choice") or "")
        if choice in by_id and "llm_score" in by_id[choice] and by_id[choice]["llm_score"] > 0:
            by_id[choice]["score"] = max(by_id[choice]["score"], 100.0)
        if isinstance(answer.get("frage"), str) and answer["frage"].strip() and not any(
                "llm_score" in item and item["llm_score"] > 0 for item in rated):
            frage = answer["frage"].strip()[:300]
    rated.sort(key=lambda item: (item["score"], item.get("llm_score", 0), item.get("base_score", 0)), reverse=True)
    return rated, frage


def lokale_wahl(text: str, plaene: list[dict]) -> dict | None:
    """Pick a curated plan from the body catalogue by unique title/name/tags match. None -> search the web."""
    if not plaene:
        return None
    criteria = _base_request(text)
    want = " ".join([*(criteria.get("queries") or []), str(criteria.get("wish") or "")])
    tokens = _tokens(want)
    if not tokens:
        return None
    lowered = text.lower()
    scored = []
    for plan in plaene:
        tags = plan.get("tags") or []
        haystack = " ".join([str(plan.get("titel") or ""), str(plan.get("name") or "").replace("_", " "),
                             str(plan.get("art") or ""), *[str(tag).replace("_", " ") for tag in tags]]).lower()
        hits = sum(1 for token in tokens if token in haystack)
        if hits == len(tokens):
            name_words = str(plan.get("name") or "").replace("_", " ").lower()
            score = hits * 10 + (6 if name_words and name_words in lowered else 0) + (3 if plan.get("art") in tokens else 0)
            scored.append((score, plan))
    if not scored:
        return None
    scored.sort(key=lambda entry: entry[0], reverse=True)
    if len(scored) > 1 and scored[0][0] == scored[1][0]:
        return None
    return scored[0][1]


def suche_und_waehle(text: str, *, llm=None, search=None, importer=None, progress=None) -> tuple[str, str, bool]:
    """(plan_name, source-or-question, ask_followup). Saves a ready internal plan in BLOCKMATE_PLANS."""
    criteria = analysiere(text, llm)
    if criteria.get("url"):
        candidate = blueprints._candidate(
            source="URL", id=re.sub(r"[^a-z0-9]+", "_", Path(criteria["url"].split("?")[0]).stem.lower()).strip("_"),
            title=Path(criteria["url"].split("?")[0]).stem or "Imported plan", url=criteria["url"])
        try:
            name, _plan = (importer or blueprints.import_candidate)(candidate)
            return name, "URL", False
        except (blueprints.SourceError, blueprints.BlueprintError, ValueError) as error:
            return "", f"I could not import that URL: {error}", True
    if not criteria.get("queries"):
        return "", criteria.get("frage") or "What exactly should I build?", True
    found = (search or blueprints.search_sources)(criteria["queries"], limit_per_source=4, progress=progress)
    if not found:
        return "", ("I found no matching blueprint on Abfielder or MineSchematic. "
                    "Tell me another word, style or size, or send a direct .litematic/.schem URL."), True
    if progress:
        progress(f"candidates: {len(found)}")
    ranked, frage = bewerte(found, criteria, llm=llm)
    if frage:
        return "", frage, True
    if progress:
        top = ranked[0] if ranked else {}
        progress(f"best: {top.get('source')} {top.get('title')} ({top.get('score')})")
    failures: list[str] = []
    for candidate in ranked[:8]:
        try:
            name, _plan = (importer or blueprints.import_candidate)(candidate)
        except blueprints.DownloadBlocked as error:
            failures.append(f"{candidate.get('source')}: {error}")
            if progress:
                progress(f"skip {candidate.get('source')} {candidate.get('id')}: {error}")
            continue
        except (blueprints.BlueprintError, blueprints.SourceError, OSError, ValueError) as error:
            failures.append(f"{candidate.get('source')}: {error}")
            if progress:
                progress(f"skip {candidate.get('source')} {candidate.get('id')}: {error}")
            continue
        return name, f"{candidate.get('source')}: {candidate.get('title')}", False
    detail = "; ".join(failures[:2])[:180]
    return "", ("I found plans, but none could be downloaded and built automatically"
                + (f" ({detail})" if detail else "") + ". Send me another style/size or a direct .litematic/.schem URL."), True
