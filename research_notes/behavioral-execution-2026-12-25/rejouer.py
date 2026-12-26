import pandas as pd,numpy as np,glob,json
def file(x):return glob.glob(x)[0]
g=pd.read_csv(file('research_notes/x*/ver*/data/g38*csv')).set_index('proxy').iloc[2:]
a=pd.read_csv(file('research_notes/indep*/evidence/feb*csv')).set_index('proxy')
t=pd.read_json(file('research_notes/indep*/evidence/feb28*jsonl'),lines=True).rename(columns={'proxy_wallet':'w','timestamp':'d'});t.d=pd.to_datetime(t.d,unit='s');t=t.sort_values('d')
r=pd.read_csv(file('investigations/mad*/sources/phase11/iran_time*')).rename(columns={'wallet':'w','heure_utc':'d'});r.d=pd.to_datetime(r.d)
f=pd.read_csv(file('research_notes/finan*/data/g38*'))
y=t[(t.outcome=='Yes')&(t.side=='BUY')].copy();y['cost']=y.price*y['size'];b=y[y.w.isin(g.index)].copy();b['n']=b.w.map(g.name);b['h']=b.d.dt.strftime('%d-%H')
L=json.load(open(file('investigations/collective-exposure-shifts/position-ledger/out/iran*/ladder*json')))['wallets']
from collections import defaultdict,Counter
def scan(df,lag=60):
 pairs=defaultdict(set)
 for key,z in df.groupby(['m','side','outcome','p'],sort=False):
  if len(z)<2:continue
  rows=list(zip(z.d.astype('datetime64[s]').astype('int64'),z.w,z.transaction_hash))
  for i,(s,w,h) in enumerate(rows):
   j=i-1
   while j>=0 and s-rows[j][0]<=lag:
    q,v,k=rows[j]
    if v!=w and k!=h:pairs[tuple(sorted([v,w]))].add((s//86400,key))
    j-=1
 return pairs
def report(pairs,n=2):
 c=Counter(w for pair,ev in pairs.items() if len(set(d for d,k in ev))>=n for w in pair)
 print(len(c),sum(c.values())//2,c.most_common(2));return c
t['m']='iran';t['p']=t.price.round(6)
def batches(df,lag=60):
 res=[]
 for key,z in df.groupby(['m','side','outcome','p'],sort=False):
  if len(z)<2:continue
  rows=list(zip(z.d.astype('datetime64[s]').astype('int64'),z.w,z.transaction_hash))
  j=0
  for i,(s,w,h) in enumerate(rows):
   while s-rows[j][0]>lag:j+=1
   if i==j or (i+1<len(rows) and rows[i+1][0]-rows[j][0]<=lag):continue
   block=rows[j:i+1]
   if len(set(x[2] for x in block))<2:continue
   ws=frozenset(x[1] for x in block)
   if len(ws)>1:res.append((s,key,ws))
 return sorted(res,key=lambda x:x[0])
def repeat(df,lag=60):
 z=batches(df,lag); prev=defaultdict(list);out=[]
 for i,(s,k,ws) in enumerate(z):
  inds=set()
  for w in ws:inds.update(prev[k[0],w]);prev[k[0],w].append(i)
  for j in inds:
   q,l,vs=z[j]
   if s//86400==q//86400:continue
   common=ws&vs
   if len(common)>1:out.append((len(common),pd.Timestamp(q,unit='s'),pd.Timestamp(s,unit='s'),l,k,common))
 return sorted(out,reverse=True,key=lambda x:x[0])
from pathlib import Path
out=Path(__file__).resolve().parent
def save(df,name):df.to_csv(out/(name+'.csv'),index=False,float_format='%.12g')
cut='2026-02-27 01:00'
pre=t[t.d<cut]
o=repeat(pre);core=o[0][-1];print('principal',o[0][:5],len(core),len(core-set(g.index)))
outsider,=core-set(g.index)
v=t[t.w.isin(core)].copy()
v['creation']=v.w.map(a.createdAt)
v['rang']=v.creation.rank(method='dense')
v['name']=v.w.map(g.name).fillna('Lettucehead718')
save(v,'transactions21')
print(v.groupby([v.d.dt.date,'side','outcome','p']).agg({'w':'nunique','size':'sum','d':['min','max']}))
print('first 7',v[(v.d>'2026-02-27 20:00')].head(7)[['rang','n' if 'n' in v else 'name','size']])
for lag in [15,30,60,120]:
 q=repeat(pre,lag);print('lag',lag,q[0][:5],len(q[0][-1]&core),max([x[0] for x in q if not x[-1]&core]))
control=max((x for x in o if not x[-1]&core),key=lambda x:x[0])[-1]
for ws in [core,control]:
 z=t[t.w.isin(ws)&(t.d>=cut)&(t.d<'2026-02-28 05:00')]
 print('next',len(ws),len(z),z.drop_duplicates('w').groupby(['side','outcome']).size(),max([len(x[-1]) for x in batches(z)]+[0]))
print('control members',len(control&set(a.index)))
for ts in ['2026-02-27 00:13:50','2026-02-27 21:09:57','2026-02-27 23:41:59','2026-02-28 06:54:09']:
 print('prints',ts)
 for sec in [0,60,300,1800,3600]:
  z=y[(y.d>pd.Timestamp(ts)+pd.Timedelta(seconds=sec))&~y.w.isin(core)].head(1);print(sec,z.d.iloc[0],z.price.iloc[0])
def exposure(x,day):
 i=next((j for j,s in enumerate(x['worlds']) if s.endswith(day+']') or s=='<= '+day),None)
 if i==None:return np.nan
 return round(x['shape_t1'][i]-x['shape_t1'][i+1],2)
rows=[]
for l in L:
 for j in l['timeline']:
  m=dict(j,worlds=l['worlds'])
  rows.append([l['wallet'],g.loc[l['wallet'],'name'],j['window_utc'][1],j['class'],exposure(m,'2026-02-27'),exposure(m,'2026-02-28'),exposure(m,'2026-03-01'),' '.join(j['txs'])])
h=pd.DataFrame(rows,columns=['w','name','fin_utc','classe','net27','net28','net01','tx'])
save(h,'expositions')
gg=pd.read_csv(file('research_notes/x*/ver*/data/g38*csv')).set_index('proxy')
gg['noyau']=gg.index.isin(core)
for date in ['02-27 00:00','02-27 01:00','02-27 20:00','02-28 00:00','02-28 05:00','02-28 06:00']:
 z=h[h.fin_utc<='2026-'+date].groupby('w').tail(1).set_index('w');gg[date]=z.net28
 print(date,len(z),sum(z.net28>0.01),sum(z.net28<-.01),z.net28.sum(),sum(z.net27<-.01),z.net01.sum())
save(gg.reset_index(),'g38')
print('reference',len(h),gg.loc[g.index[0]].iloc[-6:].tolist())
for date in ['02-27 01:00','02-27 20:00','02-28 00:00','02-28 05:00','02-28 06:00']:
 z=h[h.fin_utc<='2026-'+date].groupby('w').tail(1).set_index('w')
 print('tol',date,z.net28.min(),z.net28.max(),z.net28.isna().sum(),z.net28.abs().sum(),sum(z.net28>.1),sum(z.net28>z.net01))
print('first7',v[v.p==.16]['size'].sum())
print('L',len(L),sum(x['trade_rows'] for x in L))
print('names',g.loc[g.index.difference([x['wallet'] for x in L])].name)
print('exacts',(v[v.outcome=='No'].assign(q=lambda x:np.where(x.side=='BUY',x['size'],-x['size'])).groupby('w').q.sum().abs()<.01).sum())
print('r',r.type.value_counts())
def compare(df,label):
 df=df.sort_values('d');df['p']=df.price.round(6)
 q=repeat(df);print(label,len(df),df.w.nunique(),len(q),q[0][:5] if q else '-')
 s=df.assign(buy=np.where(df.side=='BUY',df.cost,0),sell=np.where(df.side=='SELL',df.cost,0)).groupby('w').agg(n=('w','size'),marches=('m','nunique'),premier=('d','min'),dernier=('d','max'),achats=('buy','sum'),ventes=('sell','sum'),transactions=('transaction_hash','nunique'))
 pos=df.groupby(['w','m']).outcome.nunique().gt(1).groupby(level=0).sum()
 s['marches_deux_issues']=pos
 s['volume_max_sur_total']=df.groupby(['w','m']).cost.sum().groupby(level=0).max()/df.groupby('w').cost.sum()
 s['plus_grand_marche']=df.groupby(['w','m']).cost.sum().reset_index().sort_values('cost').drop_duplicates('w',keep='last').set_index('w').m
 if label=='f2020':
  s=pd.read_csv(file('investigations/data-comp*/results/wallet_summary.csv')).set_index('account').join(s);s.index.name='w'
 save(s.reset_index(),label)
compare(t.assign(cost=t.price*t['size']),'Iran')
ball=pd.read_csv('investigations/ballon-dor-census/sources/TRADES.csv').rename(columns={'wallet':'w','tx':'transaction_hash','market':'m','notional':'cost'})
ball['d']=pd.to_datetime(ball.utc)
compare(ball,'Ballon')
mad=pd.read_csv(file('investigations/mad*/sources/phase11/maduro_time*')).query("type=='trade'").rename(columns={'wallet':'w','tx':'transaction_hash','usd':'cost','p_yes':'price'})
mad['side']=np.where(mad.sens.str.startswith('achat'),'BUY','SELL');mad['m']='Maduro';mad['outcome']='Yes-eq';mad['d']=pd.to_datetime(mad.heure_utc)
compare(mad,'Maduro')
F=pd.read_parquet(file('investigations/data-comp*/results/wallet_fills*')).rename(columns={'account':'w','condition_id':'m','cash':'cost','tx':'transaction_hash'})
F['d']=pd.to_datetime(F.time_utc,utc=True).dt.tz_localize(None)
for col in ['price','cost']:F[col]=F[col].astype(float)
compare(F,'f2020')
u=pd.read_json(file('research_notes/iran-solana*/evidence/polymarket_reduced/us*gz'),lines=True,dtype={'token_id':str}).rename(columns={'proxy_wallet':'w','timestamp':'d'})
u.d=pd.to_datetime(u.d,unit='s')
u['outcome']=np.where(u.token_id.str.startswith('110790'),'Yes','No')
u['cash']=u.price*u['size']
u['tape_actor']=u.w==u.transaction_hash.map(t.drop_duplicates('transaction_hash').set_index('transaction_hash').w)
u['name']=u.w.map(g.name).fillna('autre')
u.loc[u.w.str.startswith('0x6f536910'),'name']='Lettucehead718'
u['net']=np.where((u.side=='BUY')==(u.outcome=='Yes'),u['size'],-u['size'])
print('coverage',u.d.min(),u.d.max(),u.duplicated().sum(),u.token_id.nunique())
big=u[u.transaction_hash.str.startswith('0xf0056c9e')]
print(big.groupby(['outcome','side',big.name!='autre']).agg({'w':'nunique','size':'sum','cash':'sum','price':['min','max']}))
print(big[big.name!='autre'][['name','size','price']].to_string(index=False))
s=u[(u.name!='autre')&(u.d<'2026-02-28 06:00')]
print(s.groupby([s.d.dt.hour,'side','outcome','tape_actor']).agg({'net':'sum','cash':'sum','w':'nunique'}).to_string())
print(s[s.name=='Lettucehead718'].groupby(s.d.dt.hour).agg({'net':'sum','cash':'sum'}))
print(s[s.d.dt.hour==3].groupby('w').net.sum().describe())
print(u[(u.d<'2026-02-28 05:00')&(u.d>='2026-02-28 04:00')&(u.outcome=='Yes')&(u.side=='BUY')].sort_values('d').head(4)[['d','price','size']])
assert not big.duplicated().any() and abs(big.net.sum())<.0001
print('doublons sur plage ciblée',s.duplicated().sum())
save(big,'bloc035219')
save(s,'achats_groupe')
save(u.groupby('w').agg(n=('w','size'),premier=('d','min'),dernier=('d','max'),flux_directionnel=('net','sum'),volume_brut=('cash','sum')).reset_index(),'Iran_deux_faces')
print('composition',len(set(big.w)&core),len(set(big.w)&set(g.index)))
for ws in [core,control]:
 test=s[s.w.isin(ws)]
 print('in full tape',len(set(u[u.d.between('2026-02-28','2026-02-28 05:59:59')].w)&ws))
 print('nuit',u[(u.d>='2026-02-28')&(u.d<'2026-02-28 06:00')&u.w.isin(ws)].groupby(['side','outcome']).agg({'w':'nunique','cash':'sum'}))
print('Lettuce',s[s.name=='Lettucehead718'].groupby(s.price.round(4)).agg({'net':'sum','cash':'sum'}))
print('après',y[y.d>'2026-02-28 03:52:19'].head(1))
print('test',s[s.d.dt.hour==3].groupby('w').net.sum().reindex(gg.index).fillna(0).loc[h.w.unique()].sum())
print('poids',s.groupby('name').cash.sum().describe())
print('rangs et total',len(v),len(t),len(u))
assert len(core)==21 and len(big)==66 and len(L)==35
assert abs(big[big.name!='autre'].cash.sum()-39997.88)<.001
assert abs(gg['02-28 05:00'].sum()-1182004.19)<.01
save(pd.read_csv(file('investigations/mad*/sources/phase2/TABLE5_population_iran.csv')).query("wallet==@outsider"),'phase2')
nuit=u[(u.d>='2026-02-28')&(u.d<'2026-02-28 06:00')]
save(nuit[nuit.w.isin(core|control)].assign(groupe=lambda x:np.where(x.w.isin(core),'21','12')),'comparaison')
for group in [core,control]:
 for end in ['2026-02-28 03:52:19','2026-02-28 06:00']:
  z=nuit[nuit.w.isin(group)&(nuit.d<end)]
  print(end,z.w.nunique(),z.cash.sum(),z.net.sum(),z.groupby('tape_actor').cash.sum())
print('premiers ordres individuels')
for prefix in ['0x5e0b0','0x95bd1']:
 ar=json.load(open(file('research_notes/iran-cluster-e-net*/evidence/polymarket_reduced/pm_v2activity_'+prefix+'*p000.json')))
 print([row for row in ar['data'] if row['transaction_hash'].startswith('0xd05eead5')])
