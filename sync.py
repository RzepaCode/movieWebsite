# Pobiera RSS z Letterboxd i dopisuje nowe seanse do data.json
import json, os, re, html, urllib.request
import xml.etree.ElementTree as ET

USER = "Thismacc"
NS = {"l": "https://letterboxd.com", "t": "https://themoviedb.org"}

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (moje-kino sync)"})
    return urllib.request.urlopen(req, timeout=30).read()

def upsert(rows, new, fields):
    for r in rows:
        if all(r.get(f) == new[f] for f in fields):
            r.update({k: v for k, v in new.items() if k != "Date"})
            return
    rows.append(new)

store = json.load(open("data.json", encoding="utf-8"))
d, img = store["data"], store["img"]
before = json.dumps(store, sort_keys=True)
key = os.environ.get("TMDB_KEY")
items = ET.fromstring(get(f"https://letterboxd.com/{USER}/rss/")).findall("./channel/item")

for it in reversed(items):
    val = lambda tag: it.findtext("l:" + tag, "", NS)
    name, year, day = val("filmTitle"), val("filmYear"), val("watchedDate")
    if not name:
        continue
    k = f"{name}|{year}"
    base = {"Date": day or "", "Name": name, "Year": year, "Letterboxd URI": it.findtext("link", "")}
    rating = val("memberRating")
    if not any(f"{f['Name']}|{f['Year']}" == k for f in d["watched"]):
        d["watched"].append(dict(base))
    if rating:
        upsert(d["ratings"], {**base, "Rating": rating}, ["Name", "Year"])
    desc = it.findtext("description", "")
    if day:
        entry = {**base, "Rating": rating, "Watched Date": day, "Rewatch": "Yes" if val("rewatch") == "Yes" else ""}
        upsert(d["diary"], entry, ["Name", "Year", "Watched Date"])
        if it.findtext("guid", "").startswith("letterboxd-review"):
            text = re.sub(r"<p>\s*<img[^>]*>\s*</p>", "", desc)
            text = html.unescape(re.sub(r"<[^>]+>", "", text.replace("</p>", "\n\n"))).strip()
            upsert(d["reviews"], {**entry, "Review": text}, ["Name", "Year", "Watched Date"])
    d["watchlist"] = [f for f in d["watchlist"] if f"{f['Name']}|{f['Year']}" != k]
    poster = re.search(r'<img src="([^"]+)"', desc)
    if poster and not img.get(k):
        img[k] = poster.group(1)
    tmdb = it.findtext("t:movieId", "", NS)
    if key and tmdb and not img.get("bd:" + k):
        try:
            m = json.loads(get(f"https://api.themoviedb.org/3/movie/{tmdb}?api_key={key}"))
            if m.get("backdrop_path"):
                img["bd:" + k] = "https://image.tmdb.org/t/p/w1280" + m["backdrop_path"]
        except Exception as e:
            print("TMDB:", name, type(e).__name__)

if json.dumps(store, sort_keys=True) != before:
    json.dump(store, open("data.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("Zaktualizowano data.json")
else:
    print("Brak nowości")
