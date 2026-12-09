#!/usr/bin/env python3
"""Fetch arXiv metadata (title, authors, year) from the official API; optionally fetch paper text.
usage: arxiv_meta.py <id> [<id> ...]            -> JSON list on stdout
       arxiv_meta.py --text <id> [<id> ...]     -> also writes papers/<id>.txt (needs pdftotext or PyMuPDF)
Standard library only."""
import sys, json, re, time, os, subprocess, urllib.request, xml.etree.ElementTree as ET
NS = {"a": "http://www.w3.org/2005/Atom"}
def clean(i): return re.sub(r"v\d+$", "", re.sub(r"(?i)^arxiv:", "", i.strip()))
def meta(ids):
    url = "https://export.arxiv.org/api/query?max_results=%d&id_list=%s" % (len(ids), ",".join(ids))
    for k in range(3):
        try: x = urllib.request.urlopen(url, timeout=60).read(); break
        except Exception:
            if k == 2: raise
            time.sleep(5)
    out = {}
    for e in ET.fromstring(x).findall("a:entry", NS):
        aid = clean(e.find("a:id", NS).text.split("/abs/")[-1])
        out[aid] = {"arxiv_id": aid, "title": " ".join(e.find("a:title", NS).text.split()),
                    "authors": [a.find("a:name", NS).text for a in e.findall("a:author", NS)],
                    "year": int(e.find("a:published", NS).text[:4])}
    return [out.get(i, {"arxiv_id": i, "error": "not found"}) for i in ids]
def text(i):
    os.makedirs("papers", exist_ok=True); pdf = "/tmp/%s.pdf" % i.replace("/", "_")
    urllib.request.urlretrieve("https://export.arxiv.org/pdf/" + i, pdf)
    dst = "papers/%s.txt" % i.replace("/", "_")
    try: subprocess.run(["pdftotext", "-layout", pdf, dst], check=True)
    except Exception:
        import fitz; open(dst, "w").write("\n".join(p.get_text() for p in fitz.open(pdf)))
    return dst
if __name__ == "__main__":
    args = sys.argv[1:]; want_text = "--text" in args
    ids = [clean(a) for a in args if a != "--text"]
    if not ids: sys.exit(__doc__)
    m = meta(ids); print(json.dumps(m, indent=1, ensure_ascii=False))
    if want_text:
        for i in ids: print("wrote", text(i), file=sys.stderr)
