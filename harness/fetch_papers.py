"""Fetch arXiv PDFs for tasks and convert once to frozen text. Manifest (with hashes) is committed; text is not."""
import os, subprocess, sys, json, time, argparse, urllib.request, re, datetime
import fitz, common as C
ap = argparse.ArgumentParser(); ap.add_argument("--split",nargs="+",default=["dev","heldout"]); ap.add_argument("--jobs",type=int,default=3); ap.add_argument("--tasks",nargs="*"); ap.add_argument("--reconvert",action="store_true"); a = ap.parse_args()
ids = sorted({p["arxiv_id"] for s in a.split for f in (C.REPO/"eval/tasks"/s).glob("*.json")
              if not a.tasks or f.stem in a.tasks for p in json.loads(f.read_text())["papers"]})
pdfd = C.DATA_DIR/"papers_pdf"; pdfd.mkdir(parents=True,exist_ok=True); C.TEXT_DIR.mkdir(parents=True,exist_ok=True)
mf = C.DATA_DIR/"MANIFEST.json"; man = json.loads(mf.read_text()) if mf.exists() else {}
bad = []; import threading; LOCK = threading.Lock()
def latest_version(i):
    x = urllib.request.urlopen("https://export.arxiv.org/api/query?id_list="+i,timeout=60).read().decode()
    m = re.search(r"<id>http://arxiv.org/abs/%s(v\d+)</id>" % re.escape(i), x); time.sleep(3)
    assert m, "no version from API"; return m.group(1)
LIG = {"\ufb00":"ff","\ufb01":"fi","\ufb02":"fl","\ufb03":"ffi","\ufb04":"ffl","\ufb05":"st","\ufb06":"st"}
def clean_text(t):
    """Same for every condition: NFC, ligatures expanded, control chars/NUL/lone surrogates dropped."""
    import unicodedata
    t = unicodedata.normalize("NFC", t.encode("utf8","replace").decode("utf8"))
    for k, v in LIG.items(): t = t.replace(k, v)
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f\ufffd]", "", t)
def expected_size(url):
    h = subprocess.run(["curl","-sIL","-m","60","-A","a9-course-project/0.1",url],capture_output=True,text=True).stdout
    v = [l.split(":",1)[1].strip() for l in h.splitlines() if l.lower().startswith("content-length")]
    return int(v[-1]) if v else -1
def one(i):
    pdf, txt = pdfd/(C.safe(i)+".pdf"), C.TEXT_DIR/(C.safe(i)+".txt")
    if i in man and txt.exists() and C.sha(txt.read_bytes())==man[i]["txt_sha256"] and not a.reconvert: return
    # a manifest entry pins the version, so a re-fetch reproduces the same PDF
    try:
        ver = man.get(i,{}).get("version") or latest_version(i)
        url = "https://export.arxiv.org/pdf/"+i+ver          # export mirror: same bytes as arxiv.org/pdf
        if not pdf.exists():
            # arXiv throttles PDF bodies (~10 KB/s observed). Resume with curl, then accept the file only if
            # its size equals the server Content-Length (two concurrent writers once produced oversized files).
            tmp = "%s.part.%d" % (pdf, os.getpid())
            for k in range(6):
                subprocess.run(["curl","-sSL","-C","-","-m","600","-A","a9-course-project/0.1","-o",tmp,url])
                cl = expected_size(url)
                if os.path.exists(tmp) and os.path.getsize(tmp) == cl: break
                if os.path.exists(tmp) and os.path.getsize(tmp) > cl: os.remove(tmp)
            else: raise RuntimeError("incomplete download")
            d = open(tmp,"rb").read(); assert d[:4]==b"%PDF", "not a pdf"; os.replace(tmp,pdf); time.sleep(3)
        d = pdf.read_bytes(); doc = fitz.open(str(pdf))
        t = clean_text("\n\n".join(p.get_text("text") for p in doc)).encode("utf8")
        h = C.sha(t)
        if i in man and man[i]["txt_sha256"]!=h and not a.reconvert: print("HASH CHANGED",i)
        txt.write_bytes(t)
        man[i] = {"pdf_bytes":len(d),"url":"https://arxiv.org/pdf/"+i+ver,"fetched_via":url,"version":ver,"pdf_sha256":C.sha(d),"txt_sha256":h,"pages":len(doc),
                  "words":len(t.split()),"tool":"pymupdf "+fitz.VersionBind+" get_text('text') + clean_text v1","fetched":datetime.date.today().isoformat()}
        with LOCK: mf.write_text(json.dumps(man,indent=1,sort_keys=True))
        print("ok",i,ver,len(t.split()),flush=True)
    except Exception as e: bad.append(i); print("FAIL",i,repr(e)[:150],flush=True)
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(a.jobs) as ex: list(ex.map(one, ids))
print("total",len(ids),"failed",bad); sys.exit(bool(bad))
