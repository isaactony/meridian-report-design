import pandas as pd, numpy as np
R='https://raw.githubusercontent.com/isaactony/meridian-retail-fabri/main/data/raw/'
rd=lambda f: pd.read_csv(R+f,dtype=str,keep_default_na=False)
def pdte(s):
    s=s.str.strip(); o=pd.Series(pd.NaT,index=s.index)
    for f in('%Y-%m-%d','%d/%m/%Y','%Y/%m/%d','%d-%b-%Y'): o=o.fillna(pd.to_datetime(s,format=f,errors='coerce'))
    return o
mon=lambda s: pd.to_numeric(s.str.replace(r'[£$,\s]','',regex=True),errors='coerce')
p=rd('products.csv'); p['unit_cost']=mon(p.unit_cost);p['list_price']=mon(p.list_price)
m=p[p.category.str.strip()!=''].drop_duplicates('subcategory').set_index('subcategory').category
p['category']=np.where(p.category.str.strip()=='',p.subcategory.map(m),p.category)
o=pd.concat([rd(f'orders_{y}.csv') for y in(2023,2024,2025)]); o['date']=pdte(o.order_date); o=o.drop_duplicates('order_id')
l=rd('order_lines.csv'); l['quantity']=pd.to_numeric(l.quantity,errors='coerce'); l['unit_price']=mon(l.unit_price); l['disc']=pd.to_numeric(l.discount_pct,errors='coerce').fillna(0)
l=l[l.quantity>0].drop_duplicates(['order_id','line_number'])
f=l.merge(o[o.order_status!='Cancelled'],on='order_id').merge(p[['product_id','product_name','category','subcategory','unit_cost']],on='product_id',how='left')
f['gross']=f.quantity*f.unit_price; f['da']=(f.gross*f.disc).round(2); f['net']=f.gross-f.da; f['gp']=f.net-f.quantity*f.unit_cost
r=rd('returns.csv'); r['date']=pdte(r.return_date); r['refund']=mon(r.refund_amount); r['q']=r.quantity_returned.astype(int); r=r.merge(o[['order_id','store_id']],on='order_id',how='left').merge(p[['product_id','category','subcategory']],on='product_id',how='left')
t=rd('sales_targets.csv'); t['target']=t.target_amount.astype(float); t['month']=pd.PeriodIndex(t.month,freq='M')
s=rd('stores.csv'); f['month']=f.date.dt.to_period('M'); r['month']=r.date.dt.to_period('M'); f['y']=f.date.dt.year; r['y']=r.date.dt.year; t['y']=t.month.dt.year
