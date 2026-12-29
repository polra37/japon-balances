"""Descarga el comunicado de resultados (anexo 99 del 8-K 2.02) de cada empresa y fecha de lista.csv. Salida: comunicados.json.gz"""
import csv, gzip, html, json, os, re, time, urllib.request
ua = os.environ.get("SEC_USER_AGENT", "").strip()
if "@" not in ua: raise SystemExit("Falta el secreto SEC_USER_AGENT (nombre y correo)")
def pide(u):
    for k in range(4):
        time.sleep(.25)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ua}), timeout=90) as r: return r.read().decode("utf-8", "replace")
        except Exception as e: err = getattr(e, "code", type(e).__name__); time.sleep(5 * (k + 1))
    print("fallo", u, err, flush=True); return None
def limpia(t):
    t = re.sub(r"(?is)<(script|style|ix:header).*?</\1>", " ", t); t = re.sub(r"(?i)</(p|div|tr|li|h\d)>|<br[^>]*>", "\n", t); t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t\xa0\u200b]+", " ", t)).strip()
L = {}
for r in csv.DictReader(open("lista.csv")): L.setdefault(int(r["cik"]), []).append(r["fecha"])
out, mal = [], []
for cik, fs in L.items():
    s = pide(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    if not s: mal += [(cik, f, "sin indice") for f in fs]; continue
    j = json.loads(s)["filings"]; B = [j["recent"]]
    for x in j.get("files", []):
        if x["filingTo"] >= min(fs): y = pide("https://data.sec.gov/submissions/" + x["name"]); B += [json.loads(y)] if y else []
    H = {}
    for b in B:
        for a, d, f, i in zip(b["accessionNumber"], b["filingDate"], b["form"], b["items"]):
            if f in ("8-K", "8-K/A") and "2.02" in (i or ""): H.setdefault(d, []).append(a)
    for f in fs:
        T = []
        for a in H.get(f, []):
            x = pide(f"https://www.sec.gov/Archives/edgar/data/{cik}/{a.replace('-', '')}/{a}.txt") or ""
            for d in re.findall(r"(?s)<DOCUMENT>(.*?)</DOCUMENT>", x):
                t = re.search(r"<TYPE>([^\n<]+)", d).group(1).strip(); c = re.search(r"(?s)<TEXT>(.*?)</TEXT>", d)
                if c and (t.startswith("EX-99") or t.startswith("8-K")): T.append(dict(tipo=t, acc=a, texto=limpia(c.group(1))[:60000]))
        if T: out.append(dict(cik=cik, fecha=f, docs=T))
        else: mal.append((cik, f, "sin documento"))
os.makedirs("out", exist_ok=True)
with gzip.open("out/comunicados.json.gz", "wt", encoding="utf-8") as g: json.dump(out, g)
open("out/log.txt", "w").write(f"bajados {len(out)} fallos {len(mal)}\n" + "\n".join(map(str, mal))); print("bajados", len(out), "fallos", len(mal))
