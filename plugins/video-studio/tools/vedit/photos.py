"""Find and download public-domain photos from Wikimedia Commons, with licence + credit recorded.

  vs photos search "query" [-n 8]          list candidates (PD / CC0 / US-gov only) with licence and credit
  vs photos get "File:Name.jpg" OUT_DIR [--width 1600]   download one and append to OUT_DIR/credits.json

Only images whose Commons licence short name is public domain, CC0 or US-government work are listed; everything
else (CC-BY, CC-BY-SA, fair use, unknown) is hidden so it cannot slip into a video by accident. Always eyeball
the file page too: Commons licence tags are crowd-sourced and not legal advice (flag to Legal for client work).
"""
import argparse, json, re, sys, urllib.parse, urllib.request
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "video-studio-photos/0.1 (open-source video tool)"}
OK = re.compile(r"public domain|^pd\b|^pd-|cc0|cc zero|no restrictions|usgov|united states government", re.I)


def api(**p) -> dict:
    p["format"] = "json"
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(p), headers=UA)
    return json.load(_open(req, 30))


def _open(req, timeout):
    """urlopen with polite retry: Commons answers 429 when a shared IP is busy."""
    import time, urllib.error
    for k in range(8):
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or k == 7:
                raise
            time.sleep(float(e.headers.get("Retry-After") or 10 * (k + 1)))


def info(titles: str, width: int = 1600) -> list[dict]:
    d = api(action="query", titles=titles, prop="imageinfo", iiprop="url|size|extmetadata|mime",
            iiurlwidth=width)
    out = []
    for pg in d.get("query", {}).get("pages", {}).values():
        ii = (pg.get("imageinfo") or [None])[0]
        if not ii or not ii["mime"].startswith("image/") or ii["mime"] == "image/svg+xml":
            continue
        m = ii["extmetadata"]
        lic = m.get("LicenseShortName", {}).get("value", "")
        out.append({"title": pg["title"], "license": lic, "ok": bool(OK.search(lic)),
                    "credit": re.sub("<[^>]+>", "", m.get("Artist", {}).get("value", "unknown")).strip()[:120],
                    "w": ii["width"], "h": ii["height"], "thumb": ii.get("thumburl", ii["url"]).replace("//thumb.wikimedia.org/", "//upload.wikimedia.org/"), "url": ii["url"],
                    "page": ii["descriptionurl"]})
    return out


def search(q: str, n: int) -> list[dict]:
    d = api(action="query", list="search", srsearch=q, srnamespace=6, srlimit=min(50, n * 4))
    if not d.get("query", {}).get("search"):
        return []
    titles = "|".join(h["title"] for h in d["query"]["search"])
    res = [r for r in info(titles) if r["ok"] and min(r["w"], r["h"]) >= 600]
    return res[:n]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search"); s.add_argument("query"); s.add_argument("-n", type=int, default=8)
    g = sub.add_parser("get"); g.add_argument("title"); g.add_argument("out", type=Path); g.add_argument("--width", type=int, default=1600)
    g.add_argument("--name")
    a = ap.parse_args()
    if a.cmd == "search":
        for r in search(a.query, a.n):
            print(f'{r["title"]} | {r["w"]}x{r["h"]} | {r["license"]} | {r["credit"]}')
        return
    r = info(a.title if a.title.startswith("File:") else "File:" + a.title, a.width)
    if not r or not r[0]["ok"]:
        sys.exit("not found, or licence not clearly public domain: " + (r[0]["license"] if r else "?"))
    r = r[0]; a.out.mkdir(parents=True, exist_ok=True)
    name = a.name or re.sub(r"[^A-Za-z0-9]+", "_", Path(r["title"]).stem)[:40] + ".jpg"
    req = urllib.request.Request(r["thumb"], headers=UA)
    (a.out / name).write_bytes(_open(req, 60).read())
    cf = a.out / "credits.json"
    cr = json.loads(cf.read_text()) if cf.exists() else {}
    cr[name] = {k: r[k] for k in ("title", "license", "credit", "page")}
    cf.write_text(json.dumps(cr, indent=1))
    print(a.out / name, r["license"])


if __name__ == "__main__":
    main()
