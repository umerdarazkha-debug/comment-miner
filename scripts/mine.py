#!/usr/bin/env python3
"""comment-miner: normalise comments, drop spam, cluster repeated questions, requests and objections.

Usage:
  python3 scripts/mine.py --input FILE_OR_DIR [FILE_OR_DIR ...] --out OUT_DIR
      [--min-size 2] [--top 10] [--now YYYY-MM-DD] [--json]
Stdlib only (Python 3.9+).
"""
import argparse
import csv
import datetime as dt
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SYN_PATH = os.path.join(HERE, "..", "references", "synonyms.json")

# ---------- input shapes ----------
TEXT_KEYS = ["text", "comment", "textoriginal", "textdisplay", "comment text", "message", "body"]
AUTHOR_KEYS = ["author", "username", "authordisplayname", "user", "from", "author name"]
VIDEO_KEYS = ["video", "video_id", "videoid", "post", "media", "media_id", "permalink"]
DATE_KEYS = ["date", "published", "publishedat", "timestamp", "time", "created_at", "created"]
LIKE_KEYS = ["likes", "likecount", "like_count", "like count"]


def pick(d, keys):
    low = {str(k).strip().lower(): v for k, v in d.items()}
    for k in keys:
        if k in low and low[k] not in (None, ""):
            return low[k]
    return ""


def clean_text(s):
    s = html.unescape(str(s))
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s) if re.search(r"</?a\b|</?b>|</?i>", s) else s
    return re.sub(r"\s+", " ", s).strip()


def parse_date(v):
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)) or re.fullmatch(r"\d{9,11}(\.\d+)?", str(v).strip()):
        try:
            return dt.datetime.fromtimestamp(float(v), dt.timezone.utc).replace(tzinfo=None).date()
        except (OSError, ValueError):
            return None
    s = str(v).strip()
    s = re.sub(r"Z$", "", s)
    s = re.sub(r"[+-]\d\d:?\d\d$", "", s)
    s = re.sub(r"\.\d+$", "", s)
    for f in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%m/%d/%Y %I:%M %p",
              "%m/%d/%Y", "%b %d, %Y"):
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def mk(text, author, video, date, likes, source):
    try:
        likes = int(float(likes)) if likes not in ("", None) else 0
    except ValueError:
        likes = 0
    return {"text": clean_text(text), "author": str(author or "").strip(), "video": str(video or "").strip(),
            "date": parse_date(date), "likes": likes, "source": source}


def from_youtube(data, source):
    out = []
    for it in data.get("items", []):
        sn = it.get("snippet", {})
        vid = sn.get("videoId", "")
        tops = [sn.get("topLevelComment", {})] + it.get("replies", {}).get("comments", [])
        for c in tops:
            cs = c.get("snippet", {})
            txt = cs.get("textOriginal") or cs.get("textDisplay") or ""
            out.append(mk(txt, cs.get("authorDisplayName"), cs.get("videoId") or vid, cs.get("publishedAt"),
                          cs.get("likeCount"), source))
    return out


def from_ig_graph(items, source):
    out = []
    for c in items:
        if isinstance(c.get("from"), dict):
            c = dict(c, username=c["from"].get("username", ""))
        out.append(mk(c.get("text", ""), c.get("username", ""), c.get("media_id", ""), c.get("timestamp"),
                      c.get("like_count", 0), source))
        for r in (c.get("replies") or {}).get("data", []):
            out.append(mk(r.get("text", ""), r.get("username", ""), c.get("media_id", ""), r.get("timestamp"),
                          r.get("like_count", 0), source))
    return out


def from_ig_download(items, source):
    out = []
    for it in items:
        sm = it.get("string_map_data", {})
        get = lambda k: sm.get(k, {})
        t = get("Time").get("timestamp") or get("Time").get("value")
        out.append(mk(get("Comment").get("value", ""), "", get("Media Owner").get("value", ""), t, 0, source))
    return out


def load_file(path, notes):
    src = os.path.basename(path)
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json":
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and "items" in data:
            return from_youtube(data, src)
        if isinstance(data, dict) and isinstance(data.get("data"), list):
            return from_ig_graph(data["data"], src)
        if isinstance(data, dict):
            for v in data.values():
                if isinstance(v, list) and v and isinstance(v[0], dict) and "string_map_data" in v[0]:
                    data = v
                    break
        if isinstance(data, list) and data and isinstance(data[0], dict) and "string_map_data" in data[0]:
            return from_ig_download(data, src)
        if isinstance(data, list):
            return [mk(pick(d, TEXT_KEYS), pick(d, AUTHOR_KEYS), pick(d, VIDEO_KEYS), pick(d, DATE_KEYS),
                       pick(d, LIKE_KEYS), src) for d in data if isinstance(d, dict)]
        notes.append(f"{src}: JSON shape not recognised, skipped")
        return []
    if ext == ".csv":
        with open(path, newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
        if rows and not pick(rows[0], TEXT_KEYS) and not any(str(k).strip().lower() in TEXT_KEYS for k in rows[0]):
            notes.append(f"{src}: no text/comment column, skipped")
            return []
        return [mk(pick(r, TEXT_KEYS), pick(r, AUTHOR_KEYS), pick(r, VIDEO_KEYS), pick(r, DATE_KEYS),
                   pick(r, LIKE_KEYS), src) for r in rows]
    return []


# ---------- cleaning ----------
SPAM_PATTERNS = [
    ("url", re.compile(r"https?://|www\.|\b[a-z0-9-]+\.(?:com|net|org|io|ly|co)/\S*|\bbit\.ly\b|\bt\.me/|\bwa\.me/", re.I)),
    ("self-promo", re.compile(r"sub4sub|sub for sub|check (?:out )?my (?:channel|page|profile)|follow me\b|"
                              r"\bdm me\b|\bdm for\b|message me on|whatsapp|telegram|promo ?code|giveaway|"
                              r"free followers|subscribe to my", re.I)),
    ("money-scam", re.compile(r"\bcrypto\b|\bforex\b|\bbitcoin\b|earn \$|earn money|make money fast|"
                              r"\binvestment\b|passive income|\bsignals\b", re.I)),
    ("phone-number", re.compile(r"\+\d[\d\s-]{9,}")),
    ("character-flood", re.compile(r"(.)\1{7,}")),
]


def norm_key(t):
    return re.sub(r"[^\w]+", " ", t.lower()).strip()


def has_letters(t):
    return bool(re.search(r"[^\W_]", t))


def clean(comments, copy_paste_min_authors=3):
    kept, excluded = [], []
    for c in comments:
        if not c["text"]:
            excluded.append((c, "empty"))
            continue
        if not has_letters(c["text"]):
            excluded.append((c, "emoji-only"))
            continue
        why = next((n for n, rx in SPAM_PATTERNS if rx.search(c["text"])), None)
        if why:
            excluded.append((c, f"spam:{why}"))
            continue
        kept.append(c)
    # copy-paste across several authors
    by_text = {}
    for c in kept:
        k = norm_key(c["text"])
        if len(k) >= 20:
            by_text.setdefault(k, set()).add(c["author"].lower())
    flood = {k for k, a in by_text.items() if len(a) >= copy_paste_min_authors}
    kept2 = []
    for c in kept:
        if norm_key(c["text"]) in flood:
            excluded.append((c, "spam:copy-paste-many-authors"))
        else:
            kept2.append(c)
    seen, final = set(), []
    for c in kept2:
        key = (c["author"].lower(), norm_key(c["text"]))
        if key in seen:
            excluded.append((c, "duplicate"))
        else:
            seen.add(key)
            final.append(c)
    return final, excluded


# ---------- intent ----------
Q_START = re.compile(r"^(how|what|which|where|when|why|who|can|could|do|does|did|is|are|will|would|should|any)\b", re.I)
REQUEST = re.compile(r"\bplease (?:make|do|show|share|post|add|try|review|explain|teach)|\bcan you\b|\bcould you\b|"
                     r"\bdo a\b|\bmake a\b|\bpart (?:2|two|ii)\b|\btutorial\b|\bwould love\b|\bi need\b|\bi want\b|"
                     r"\bnext video\b|\bshow us\b|\bteach\b|\blink\b|\bbreakdown\b|\bplease\b", re.I)
OBJECTION = re.compile(r"doesn'?t work|does not work|didn'?t work|not true|\bwrong\b|\bscam\b|overrated|expensive|"
                       r"disagree|waste of|\bfake\b|misleading|clickbait|not worth|bad advice|\bfalse\b|"
                       r"\bbut\b|\bhowever\b|too (?:much|long|slow|complicated)", re.I)


def intents(text):
    q = "?" in text or bool(Q_START.match(text.strip())) or bool(REQUEST.search(text))
    return q, bool(OBJECTION.search(text))


# ---------- clustering ----------
STOP = set("""a an the and or but if so of to in on at for from with by as is are was were be been am it its this that
these those i me my we our you your he she they them his her their there here what which who whom when where why how
do does did done doing can could will would should shall may might must have has had having not no yes just very
really too also then than into out up down over about more most some any all each other such only own same s t
video videos please pls plz make made makes thanks thank love great good best nice lol use used using like get got
would one thing things way want need know see say said tell much many lot still even ever never always cant dont
doesnt didnt isnt arent wont im ive id youre thats whats its let""".split())


def load_syn(extra):
    try:
        with open(SYN_PATH, encoding="utf-8") as fh:
            syn = json.load(fh)
    except OSError:
        syn = {}
    return syn


def stem(w):
    if len(w) > 5 and w.endswith("ing"):
        return w[:-3]
    if len(w) > 4 and w.endswith("ed"):
        return w[:-2]
    if len(w) > 4 and w.endswith("es") and not w.endswith(("ses",)):
        return w[:-2] if w.endswith(("ches", "shes", "xes")) else w[:-1]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def tokens(text, syn):
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower().replace("'", "")):
        w = syn.get(w, w)
        w = syn.get(stem(w), stem(w))
        w = syn.get(w, w)
        if w in STOP or len(w) < 2 or w.isdigit() and len(w) < 2:
            continue
        out.append(w)
    return out


def features(text, syn):
    t = tokens(text, syn)
    uni = set(t)
    bi = {a + " " + b for a, b in zip(t, t[1:])}
    return uni, bi


def cluster(items, syn, min_size):
    feats = [features(c["text"], syn) for c in items]
    unassigned = set(range(len(items)))
    clusters = []
    while True:
        df = {}
        for i in unassigned:
            for term in feats[i][0] | feats[i][1]:
                df.setdefault(term, set()).add(i)
        cands = [(len(s), " " in t, t) for t, s in df.items() if len(s) >= min_size]
        if not cands:
            break
        cands.sort(key=lambda x: (-x[0], not x[1], x[2]))
        n, _, term = cands[0]
        members = sorted(df[term])
        co = {}
        for i in members:
            for t in feats[i][0]:
                co[t] = co.get(t, 0) + 1
        top_co = [t for t, c in sorted(co.items(), key=lambda x: (-x[1], x[0])) if t != term and c >= max(2, len(members) * 0.6)]
        base = term.split()
        terms = [term] + [t for t in top_co if t not in base][:3]
        clusters.append({"terms": terms, "members": members})
        unassigned -= set(members)
    return clusters, sorted(unassigned)


def summarize(items, cl, now, kind):
    ms = [items[i] for i in cl["members"]]
    dates = [m["date"] for m in ms if m["date"]]
    latest = max(dates) if dates else None
    ex = sorted(ms, key=lambda m: (-m["likes"], -(m["date"].toordinal() if m["date"] else 0)))[:5]
    vids = {}
    for m in ms:
        if m["video"]:
            vids[m["video"]] = vids.get(m["video"], 0) + 1
    return {"kind": kind, "terms": cl["terms"], "count": len(ms),
            "unique_authors": len({m["author"].lower() for m in ms if m["author"]}),
            "likes_total": sum(m["likes"] for m in ms),
            "latest": latest.isoformat() if latest else None,
            "recent_14d": sum(1 for d in dates if (now - d).days <= 14),
            "videos": sorted(vids, key=lambda v: -vids[v])[:3],
            "examples": [{"text": m["text"], "author": m["author"], "date": m["date"].isoformat() if m["date"] else None,
                          "likes": m["likes"]} for m in ex],
            "name": None, "ideas": [], "objections_to_answer": []}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--min-size", type=int, default=2)
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--now", help="YYYY-MM-DD, default today")
    ap.add_argument("--json", action="store_true", help="print clusters.json to stdout")
    a = ap.parse_args()
    now = dt.date.fromisoformat(a.now) if a.now else dt.date.today()
    syn = load_syn(None)

    notes, comments = [], []
    for p in a.input:
        paths = [p]
        if os.path.isdir(p):
            paths = [os.path.join(r, f) for r, _, fs in os.walk(p) for f in sorted(fs)
                     if f.lower().endswith((".csv", ".json"))]
            paths.sort()
        for fp in paths:
            comments += load_file(fp, notes)
    if not comments:
        raise SystemExit("No comments found. " + " ".join(notes))
    kept, excluded = clean(comments)

    qr = [c for c in kept if intents(c["text"])[0]]
    ob = [c for c in kept if intents(c["text"])[1]]
    qcl, qleft = cluster(qr, syn, a.min_size)
    ocl, oleft = cluster(ob, syn, a.min_size)
    results = [summarize(qr, c, now, "question_or_request") for c in qcl] + \
              [summarize(ob, c, now, "objection") for c in ocl]

    def rank_key(r):
        return (-r["count"], "" if not r["latest"] else "".join(chr(255 - ord(ch)) for ch in r["latest"]), r["terms"][0])
    qres = sorted([r for r in results if r["kind"] == "question_or_request"], key=rank_key)
    ores = sorted([r for r in results if r["kind"] == "objection"], key=rank_key)
    for i, r in enumerate(qres, 1):
        r["id"] = f"Q{i}"
    for i, r in enumerate(ores, 1):
        r["id"] = f"O{i}"
    reasons = {}
    for _, why in excluded:
        reasons[why] = reasons.get(why, 0) + 1
    out = {"stats": {"input": len(comments), "kept": len(kept), "excluded": len(excluded),
                     "excluded_by_reason": reasons, "question_or_request_comments": len(qr),
                     "unclustered_questions": len(qleft), "objection_comments": len(ob),
                     "unclustered_objections": len(oleft), "now": now.isoformat(), "min_size": a.min_size},
           "question_clusters": qres[:a.top], "objection_clusters": ores[:a.top], "notes": notes}

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "clusters.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    with open(os.path.join(a.out, "excluded.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["reason", "author", "date", "text", "source"])
        for c, why in excluded:
            w.writerow([why, c["author"], c["date"] or "", c["text"], c["source"]])
    with open(os.path.join(a.out, "comments-clean.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["text", "author", "video", "date", "likes", "source"])
        for c in kept:
            w.writerow([c["text"], c["author"], c["video"], c["date"] or "", c["likes"], c["source"]])
    md = ["# Comment mining", "",
          f"{len(comments)} comments read, {len(kept)} kept, {len(excluded)} excluded "
          f"({', '.join(f'{k}: {v}' for k, v in sorted(reasons.items())) or 'none'}).", "",
          "Ranked by number of comments, then by latest date. Names and ideas are written by Claude in the next step.", ""]
    for title, rs in (("Questions and requests", qres[:a.top]), ("Objections", ores[:a.top])):
        md += [f"## {title}", ""]
        if not rs:
            md += ["None found with at least " + str(a.min_size) + " comments.", ""]
        for r in rs:
            md.append(f"### {r['id']}: {', '.join(r['terms'])}  ({r['count']} comments, {r['unique_authors']} authors, "
                      f"latest {r['latest']}, {r['recent_14d']} in last 14 days)")
            for e in r["examples"]:
                md.append(f"- {e['text']} ({e['likes']} likes)")
            md.append("")
    md += [f"Questions left unclustered: {len(qleft)}. Objections left unclustered: {len(oleft)}.", ""]
    for n in notes:
        md.append(f"NOTE: {n}")
    with open(os.path.join(a.out, "mined.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        print("\n".join(md))


if __name__ == "__main__":
    main()
