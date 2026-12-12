import time
from pathlib import Path
import numpy as np
import pandas as pd
from retrieval import build_engine

BASE=Path(__file__).resolve().parent
engine=build_engine()
metode=engine.methods
queries=pd.read_csv(BASE/'data/queries.csv')
valid=pd.read_csv(BASE/'data/label_revisi.csv',dtype={'doc_id':str})
assert len(queries)>=20 and not valid[['qid','doc_id']].duplicated().any()

rows=[(int(qid),q,d,nama) for qid,q in queries.itertuples(index=False,name=None)
      for nama,fn in metode.items() for d in fn(q,5).doc_id]
pool=pd.DataFrame(rows,columns=['qid','query','doc_id','metode'])
pool=pool.groupby(['qid','query','doc_id'],as_index=False)['metode'].agg(' | '.join)
pool=pool.merge(valid,on=['qid','doc_id'],how='left',validate='one_to_one')
actual=set(map(tuple,pool[['qid','doc_id']].itertuples(index=False,name=None)))
expected=set(map(tuple,valid[['qid','doc_id']].itertuples(index=False,name=None)))
if actual!=expected or pool.relevan_manual.isna().any():
    raise ValueError(f'Label tidak cocok dengan hasil retrieval: kandidat={len(actual)}, label={len(expected)}. Periksa model dan versi data.')

nilai=pool.set_index(['qid','doc_id']).relevan_manual.astype(int).to_dict()
nrel=pool.groupby('qid').relevan_manual.sum().to_dict()
diskon=1/np.log2(np.arange(2,7))
posisi={d:i for i,d in enumerate(engine.df_final.doc_id)}
rekap=[]; error=[]; per_kueri=[]
for nama,fn in metode.items():
    metrik=[]
    for qid,q in queries.itertuples(index=False,name=None):
        hasil=fn(q,5)
        rel=np.array([nilai[(qid,d)] for d in hasil.doc_id]+[0]*(5-len(hasil)))
        p5=rel.sum()/5
        mrr=1/(np.flatnonzero(rel)[0]+1) if rel.any() else 0
        ideal=diskon[:min(5,int(nrel[qid]))].sum()
        ndcg=rel@diskon/ideal if ideal else 0
        metrik.append((p5,mrr,ndcg)); per_kueri.append((nama,q,p5,mrr,ndcg))
        for rank,r in enumerate(hasil.itertuples(index=False),1):
            if nilai[(qid,r.doc_id)]==1: continue
            i=posisi[r.doc_id]; pos,neg=engine.batasan_tanpa(q)
            terms=set(engine.tokenisasi(pos)); ada=engine.title_sets[i] | engine.ing_sets[i]
            cocok,hilang=sorted(terms&ada),sorted(terms-ada)
            if any(x in engine.ing_sets[i] for x in neg): alasan='Bahan yang dilarang tercantum'
            elif neg: alasan='Negasi / konteks resep perlu ditinjau'
            elif not cocok: alasan='Istilah kueri tak ditemukan di judul/bahan'
            elif hilang: alasan='Istilah kueri hanya cocok sebagian'
            else: alasan='Semua istilah cocok; konteks/label perlu diperiksa'
            error.append((nama,q,rank,r.doc_id,r.Title,alasan,', '.join(cocok),', '.join(hilang),r.sumber))
    rekap.append([nama,*np.mean(metrik,axis=0).round(4)])
evaluasi=pd.DataFrame(rekap,columns=['Metode','Precision@5','MRR@5','nDCG@5'])
analisis=pd.DataFrame(error,columns=['Metode','Query','Rank','doc_id','Title','Indikasi penyebab','Istilah cocok','Istilah hilang','Sumber'])
per_kueri=pd.DataFrame(per_kueri,columns=['Metode','Query','Precision@5','MRR@5','nDCG@5'])
pola=analisis.groupby(['Metode','Indikasi penyebab']).size().reset_index(name='Jumlah')
latensi=[]
for nama,fn in metode.items():
    ms=[]
    for q in queries['query']:
        awal=time.perf_counter(); fn(q,5); ms.append((time.perf_counter()-awal)*1000)
    latensi.append([nama,*np.round([np.mean(ms),np.median(ms),np.percentile(ms,95)],2)])
latensi=pd.DataFrame(latensi,columns=['Metode','Mean_ms','Median_ms','P95_ms'])
tradeoff=evaluasi.merge(latensi,on='Metode')
dasar=tradeoff.set_index('Metode').loc['BM25-Field']
tradeoff['Delta_P@5_vs_BM25_Field']=(tradeoff['Precision@5']-dasar['Precision@5']).round(4)
tradeoff['Latensi_x_BM25_Field']=(tradeoff.Mean_ms/dasar.Mean_ms).round(2)
out=BASE/'outputs';out.mkdir(exist_ok=True)
for nama,df in [('hasil_evaluasi',evaluasi),('analisis_error',analisis),('pola_error',pola),('evaluasi_per_kueri',per_kueri),('latensi',latensi),('tradeoff',tradeoff)]:
    df.to_csv(out/f'{nama}.csv',index=False,encoding='utf-8-sig')
print(evaluasi.to_string(index=False))
print('File evaluasi tersimpan di outputs/')
