"""Descarga informes anuales de EDINET (FSA, Japón) y guarda balance, cuenta de resultados y resumen.
Uso: python descarga.py prueba AAAA-MM-DD n | python descarga.py anio AAAA
La clave se lee de la variable de entorno EDINET_API_KEY y nunca se imprime."""
import os, sys, io, time, zipfile, datetime as dt, requests, pandas as pd
K = os.environ.get('EDINET_API_KEY', '').strip()
if not K: sys.exit('Falta el secreto EDINET_API_KEY')
B = 'https://api.edinet-fsa.go.jp/api/v2/'; S = requests.Session(); PAUSA = 1.0; T0 = time.time(); LIM = 5.2 * 3600
def pide(ruta, **p):
    for i in range(6):
        try:
            r = S.get(B + ruta, params={**p, 'Subscription-Key': K}, timeout=90); time.sleep(PAUSA)
            if r.status_code == 200: return r
            print('estado', r.status_code, ruta, flush=True)
            if r.status_code in (400, 401, 403, 404): return None
        except requests.RequestException as e: print('fallo de red', type(e).__name__, ruta, flush=True)      # sin el mensaje: puede llevar la dirección con la clave
        time.sleep(20 * (i + 1))
    return None
def lista(f):
    r = pide('documents.json', date=f, type=2)
    if r is None: return None
    j = r.json(); e = str(j.get('metadata', {}).get('status', j.get('StatusCode', '')))
    if e != '200': print('lista', f, 'estado', e, str(j.get('metadata', {}).get('message', j.get('message', '')))[:120], flush=True); return None
    L = pd.DataFrame(j.get('results') or []); return L
def anuales(L): return L[(L.docTypeCode == '120') & (L.ordinanceCode == '010') & (L.csvFlag == '1')] if len(L) else L
PRE = ('jppfs_cor:', 'jpigp_cor:', 'jpdei_cor:')
def lee(doc):
    r = pide(f'documents/{doc}', type=5)
    if r is None or r.content[:2] != b'PK': return None
    o = []
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        for n in z.namelist():
            if not n.endswith('.csv') or '/jpaud' in n or n.startswith('jpaud'): continue
            x = pd.read_csv(io.BytesIO(z.read(n)), sep='\t', encoding='utf-16', dtype=str, quoting=0, on_bad_lines='skip'); x.columns = [c.strip() for c in x.columns]
            x = x.iloc[:, [0, 2, 8]].set_axis(['elem', 'ctx', 'val'], axis=1) if x.shape[1] >= 9 else None
            if x is None: continue
            e = x.elem.fillna(''); c = x.ctx.fillna('')
            m = e.str.startswith(PRE) | e.str.contains('SummaryOfBusinessResults|NumberOfIssuedShares|TotalNumberOfShares|TreasuryShares|NumberOfShares|Dividend', regex=True)
            m &= c.str.match(r'^(FilingDate|CurrentYear|Prior1Year)') & (x.val.fillna('').str.len().between(1, 40))
            m &= ~c.str.contains('ReportableSegment|Member_.*Member', regex=True) & ~e.str.contains('Directors|PureInvestment|Reason|NameOf|AddressOf|NumberOfUnits', regex=True); o.append(x[m])
    return pd.concat(o).drop_duplicates() if o else None
def baja(L, tope=None):
    R = []; mal = []
    for i, (d, s, ed, nom, pe, sub) in enumerate(L[['docID', 'secCode', 'edinetCode', 'filerName', 'periodEnd', 'submitDateTime']].itertuples(index=False)):
        if tope and i >= tope: break
        try: x = lee(d)
        except Exception as e: print('no se lee', d, type(e).__name__, flush=True); x = None
        if x is None: mal.append(d)
        else: R.append(x.assign(doc=d))
    return (pd.concat(R) if R else pd.DataFrame(columns=['elem', 'ctx', 'val', 'doc'])), mal
if __name__ == '__main__':
    os.makedirs('datos', exist_ok=True)
    if sys.argv[1] == 'prueba':
        f, n = sys.argv[2], int(sys.argv[3]); L = lista(f)
        if L is None: sys.exit('La clave o la conexión no funcionan')
        A = anuales(L); print('CLAVE CORRECTA. documentos', len(L), '| anuales', len(A), '| con código de bolsa', A.secCode.notna().sum()); L.to_parquet('datos/prueba_lista.parquet')
        A = A.sort_values('secCode', na_position='last'); t = time.time(); X, mal = baja(A, n); print('leídos', X.doc.nunique(), 'mal', len(mal), 'segundos por documento', round((time.time() - t) / max(n, 1), 1), 'filas', len(X)); X.to_parquet('datos/prueba.parquet')
    else:
        a = int(sys.argv[2]); hoy = dt.date.today()
        for m in range(1, 13):
            fn = f'datos/{a}-{m:02d}.parquet'
            if os.path.exists(fn) or dt.date(a, m, 1) > hoy: continue
            if time.time() - T0 > LIM: print('sin tiempo, se sigue en otra pasada'); break
            d = dt.date(a, m, 1); P = []; ok = True
            while d.month == m and d <= hoy:
                if d.weekday() < 5:
                    L = lista(d.isoformat())
                    if L is None: ok = False; print('lista perdida', d)
                    elif len(L): P.append(anuales(L))
                d += dt.timedelta(days=1)
            if not ok: print('mes incompleto, no se guarda', a, m); continue
            L = pd.concat(P).drop_duplicates('docID') if P else pd.DataFrame()
            if not len(L): continue
            X, mal = baja(L); L.assign(mal=L.docID.isin(mal)).astype(str).to_parquet(f'datos/lista_{a}-{m:02d}.parquet'); X.to_parquet(fn, compression='zstd')
            print(a, m, 'informes', len(L), 'fallidos', len(mal), 'filas', len(X), 'min', round((time.time() - T0) / 60), flush=True)
            os.system(f'bash guarda.sh "{a}-{m:02d}"')
