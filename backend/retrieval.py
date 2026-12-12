"""Mesin pencari resep. Metode dan bobot mengikuti notebook eksperimen."""
from pathlib import Path
from types import SimpleNamespace
import hashlib, os, re
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
CACHE_DIR = BASE / 'cache'
KORPUS = BASE / 'data' / 'korpus.csv'
KAMUS = BASE / 'data' / 'kamus.csv'

def build_engine():
    CACHE_DIR.mkdir(exist_ok=True)
    if not KORPUS.exists():
        from download_data import download
        download('korpus')
    df_raw = pd.read_csv(KORPUS, dtype=str)
    kdf_path = KAMUS
    # STEP 2 - Validasi korpus
    kolom = ['doc_id','Title','Ingredients','Steps','URL','sumber_url']
    assert set(kolom).issubset(df_raw.columns)
    df_terpilih = df_raw.dropna(subset=kolom).drop_duplicates('doc_id').reset_index(drop=True)
    a = df_terpilih.URL.str.extract(r'/id/resep/(\d+)')[0]
    b = df_terpilih.sumber_url.str.extract(r'^https://cookpad\.com/id/resep/(\d+)$')[0]
    assert a.notna().all() and a.equals(b) and df_terpilih.doc_id.is_unique
    df_final = df_terpilih[['doc_id','Title','Ingredients','Steps']].copy()
    sumber = df_terpilih.set_index('doc_id').sumber_url.to_dict()

    # STEP 3 - Normalisasi
    kdf = pd.read_csv(kdf_path).dropna(subset=['variasi','standar'])
    kamus = dict(zip(kdf.variasi.str.lower().str.strip(), kdf.standar.str.lower().str.strip()))
    pola = re.compile(r'\b(?:'+'|'.join(map(re.escape, sorted(kamus,key=len,reverse=True)))+r')\b')
    STOP = set('yang dan dengan untuk dalam dari pada atau adalah ini itu di ke jadi lalu setelah sebelum hingga serta secukupnya sedikit selera buah butir gram kg siung sendok makan teh air sdm sdt gr grm ml batang lembar bahan bumbu resep masakan menu olahan pakai menggunakan ingin buat cara mudah saja nya'.split())
    def normalisasi(x):
        x = pola.sub(lambda m: kamus[m.group()], str(x).lower())
        return re.sub(r'\s+', ' ', x).strip()
    def tokenisasi(x):
        return [t for t in re.findall(r'[a-z]+', normalisasi(x)) if len(t)>1 and t not in STOP]
    fields = {c:[tokenisasi(x) for x in df_final[c]] for c in ['Title','Ingredients','Steps']}
    judul_norm = [' '.join(x) for x in fields['Title']]
    bahan_list = [[' '.join(tokenisasi(b)) for b in str(x).split('--') if tokenisasi(b)] for x in df_final.Ingredients]

    # STEP 4 - BM25
    from rank_bm25 import BM25Okapi
    from collections import defaultdict
    n = len(df_final)
    bm25 = BM25Okapi([a+b+c for a,b,c in zip(*[fields[x] for x in ['Title','Ingredients','Steps']])])
    indeks_field = {c:BM25Okapi(v) for c,v in fields.items()}
    title_sets = list(map(set, fields['Title']))
    ing_sets = list(map(set, fields['Ingredients']))
    inverted_bahan = defaultdict(set)
    for i, tokens in enumerate(fields['Ingredients']):
        for t in set(tokens): inverted_bahan[t].add(i)

    def hasil_skor(s,k=5):
        s = np.asarray(s,float)
        idx = np.argsort(-s,kind='stable')[:int(k)]
        idx = idx[np.isfinite(s[idx]) & (s[idx]>0)]
        out = df_final.iloc[idx][['doc_id','Title','Ingredients']].copy()
        out['score'] = np.round(s[idx],4)
        out['sumber'] = out.doc_id.map(sumber)
        return out.reset_index(drop=True)

    def cari_baseline(q,k=5):
        t = tokenisasi(q)
        return hasil_skor(bm25.get_scores(t) if t else np.zeros(n),k)

    def batasan_tanpa(q):
        x = normalisasi(q)
        neg = re.findall(r'\btanpa\s+(santan|kacang|telur|susu)\b',x)
        return re.sub(r'\btanpa\s+(santan|kacang|telur|susu)\b',' ',x),neg

    def filter_tanpa(s,q):
        _,neg = batasan_tanpa(q)
        s = np.asarray(s,float).copy()
        if neg: s[[any(x in b for x in neg) for b in ing_sets]]=0
        return s

    def skor_field(q,ekspansi=False):
        positif,neg = batasan_tanpa(q)
        t = list(dict.fromkeys(tokenisasi(positif)))
        if not t:
            s = 5*indeks_field['Title'].get_scores(['tanpa']+neg) if neg else np.zeros(n)
            return filter_tanpa(s,q)
        s = sum(w*indeks_field[c].get_scores(t) for c,w in [('Title',5),('Ingredients',1.2),('Steps',.06)])
        cakupan = np.array([sum(x in a or x in b for x in t)/len(t) for a,b in zip(title_sets,ing_sets)])
        frasa = ' '.join(t)
        s = s*(.15+.85*cakupan**2) + 12*np.array([f' {frasa} ' in f' {x} ' for x in judul_norm]) + 22*np.array([frasa==x for x in judul_norm])
        if ekspansi: s += skor_ekspansi(t,s)
        return filter_tanpa(s,q)

    # STEP 5 - Query Expansion dan bahan
    from difflib import get_close_matches
    SINONIM = {'tumis':['oseng'],'oseng':['tumis'],'bakar':['panggang'],
               'panggang':['bakar'],'lada':['merica'],'merica':['lada'],
               'scallion':['daun bawang'],'daun bawang':['scallion']}
    def skor_ekspansi(t,s):
        tambahan = np.zeros(n)
        teks = ' '+' '.join(t)+' '
        for asal, variasi in SINONIM.items():
            if f' {asal} ' in teks:
                for v in variasi:
                    tv = tokenisasi(v)
                    if not set(tv).issubset(t):
                        tambahan += .4*(2*indeks_field['Title'].get_scores(tv)+.6*indeks_field['Ingredients'].get_scores(tv))
        return tambahan

    def cari_field(q,k=5,ekspansi=False):
        return hasil_skor(skor_field(q,ekspansi),k)

    def cari_bahan(q,k=5):
        bahan = [tokenisasi(x) for x in re.split(r',|\+|\s+dan\s+',str(q))]
        bahan = [x for x in bahan if x]
        if not bahan: return hasil_skor(np.zeros(n),k)
        calon = set(range(n))
        for t in {x for frasa in bahan for x in frasa}: calon &= inverted_bahan.get(t,set())
        idx = [i for i in calon if all(any(' '+' '.join(frasa)+' ' in ' '+b+' ' for b in bahan_list[i]) for frasa in bahan)]
        s = np.zeros(n)
        if idx:
            terms = [t for x in bahan for t in x]
            s[idx] = (indeks_field['Ingredients'].get_scores(terms) + .2*indeks_field['Title'].get_scores(terms))[idx]
        return hasil_skor(s,k)

    # STEP 6 - Dense Retrieval
    from sentence_transformers import SentenceTransformer

    model_nama = 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
    model = SentenceTransformer(model_nama)
    signature = hashlib.sha256(KORPUS.read_bytes()+KAMUS.read_bytes()+model_nama.encode()).hexdigest()
    cache = str(CACHE_DIR / 'embedding_resep_v3.npz')
    embedding_judul = embedding_bahan = None

    if os.path.exists(cache):
        with np.load(cache) as z:
            if str(z['signature']) == signature:
                embedding_judul, embedding_bahan = z['judul'], z['bahan']

    if embedding_judul is None:
        embedding_judul = model.encode([normalisasi(x) for x in df_final.Title],batch_size=64,normalize_embeddings=True,show_progress_bar=True)
        embedding_bahan = model.encode([normalisasi(x.replace('--',' '))[:350] for x in df_final.Ingredients],batch_size=64,normalize_embeddings=True,show_progress_bar=True)
        np.savez_compressed(cache,signature=signature,judul=embedding_judul,bahan=embedding_bahan)

    assert len(embedding_judul)==len(df_final)==len(embedding_bahan)

    def skor_dense(q):
        q = normalisasi(q)
        if not q: return np.zeros(n)
        v = model.encode(q,normalize_embeddings=True)
        w = .4 if re.search(r'\b(pakai|menggunakan|dengan|berbahan)\b',q) else .85
        return w*(embedding_judul@v)+(1-w)*(embedding_bahan@v)

    def cari_dense(q,k=5):
        return hasil_skor(filter_tanpa(skor_dense(q),q),k)

    # STEP 7 - Hybrid RRF
    def cari_hybrid(q,k=5):
        if not str(q).strip(): return hasil_skor(np.zeros(n),k)
        lexical = skor_field(q,True)
        dense = filter_tanpa(skor_dense(q),q)
        s = np.zeros(n)
        for bobot,skor in [(.8,lexical),(.2,dense)]:
            idx = np.argsort(-skor,kind='stable')[:100]
            idx = idx[np.isfinite(skor[idx]) & (skor[idx]>0)]
            s[idx] += bobot/(60+np.arange(1,len(idx)+1))
        return hasil_skor(s,k)

    methods = {'BM25': cari_baseline, 'BM25-Field': cari_field,
               'BM25-Field+QE': lambda q,k=5: cari_field(q,k,True),
               'Dense': cari_dense, 'Hybrid': cari_hybrid}
    return SimpleNamespace(df_final=df_final, methods=methods, cari_bahan=cari_bahan,
        batasan_tanpa=batasan_tanpa, tokenisasi=tokenisasi, title_sets=title_sets,
        ing_sets=ing_sets, embedding_judul=embedding_judul,
        embedding_bahan=embedding_bahan, model=model, n=n, sumber=sumber)
