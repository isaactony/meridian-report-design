"""Adds stated, seeded patterns to a copy of the generated Meridian data. Source files are never changed."""
from gold import *
rng=np.random.default_rng(2025)
D=pd.Timestamp
# 1 Brighton: everything sold at 25% off or more from July 2025
k=(f.store_id=='ST005')&(f.date>=D('2025-07-01')); f.loc[k,'disc']=f.loc[k,'disc'].clip(lower=.25)
# 2 Bristol: loses 65% of weekend orders from September 2025
oo=f.drop_duplicates('order_id'); w=oo[(oo.store_id=='ST011')&(oo.date>=D('2025-09-01'))&(oo.date.dt.weekday>=5)].order_id
gone=set(w[rng.random(len(w))<.65]); f=f[~f.order_id.isin(gone)]
# 3 York: from August 2025, 55% of second and later order lines are not sold
k=(f.store_id=='ST004')&(f.date>=D('2025-08-01'))&(f.line_number.astype(int)>1); f=f[~(k&(rng.random(len(f))<.55))]
r=r.merge(f[['order_id','product_id']].drop_duplicates(),on=['order_id','product_id'])
# 4 product pairings, all stores and years; Portsmouth attaches far more from July 2025
def attach(src,dst,prob,mask=True):
    a=f[(f.subcategory==src)&mask]; a=a[rng.random(len(a))<prob].drop_duplicates('order_id').copy()
    c=p[p.subcategory==dst].sample(len(a),replace=True,random_state=int(rng.integers(1e9))).reset_index(drop=True)
    for x in('product_id','product_name','category','subcategory','unit_cost'): a[x]=c[x].values
    a['unit_price']=c.list_price.values; a['quantity']=1; a['line_number']='9'; return a
new=[attach('Laptops','Accessories',.35),attach('Printers & Ink','Paper & Notebooks',.40),attach('Cookware','Small Appliances',.12)]
pm=(f.store_id=='ST007')&(f.date>=D('2025-07-01'))
new+=[attach(c,d,.6,pm) for c,d in(('Laptops','Headphones'),('Furniture','Decor'),('Smartphones','Headphones'),('Cycling','Fitness Equipment'))]
f=pd.concat([f]+new,ignore_index=True)
f['gross']=f.quantity*f.unit_price; f['da']=(f.gross*f.disc).round(2); f['net']=f.gross-f.da; f['gp']=f.net-f.quantity*f.unit_cost
# 5 Norwich: 60% of Home & Kitchen lines come back damaged from July 2025
a=f[(f.store_id=='ST008')&(f.date>=D('2025-07-01'))&(f.category=='Home & Kitchen')]; a=a[rng.random(len(a))<.60]
x=a[['order_id','product_id','store_id','category','subcategory']].copy(); x['date']=a.date+pd.to_timedelta(rng.integers(3,15,len(a)),'D'); x['q']=a.quantity; x['refund']=a.net; x['return_reason']='Damaged on arrival'
r=pd.concat([r,x],ignore_index=True).drop_duplicates(['order_id','product_id'],keep='last')
f['month']=f.date.dt.to_period('M'); r['month']=r.date.dt.to_period('M')
