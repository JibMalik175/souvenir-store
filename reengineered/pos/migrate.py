"""One-time, repeatable migration from the supplied comma-delimited legacy files."""
import csv, json
from pathlib import Path
from .database import Database

def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f: return list(csv.reader(f))

def migrate(source, target):
    source=Path(source); db=Database(target); db.initialize(); warnings=[]; counts={}
    with db.connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        def count(table): counts[table]=conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
        for table in ('category','product','member','discount','vendor','sale','sale_item'): count(table)
        if any(counts.values()): return {'status':'skipped','reason':'target contains data','counts':counts,'warnings':[]}
        for r in rows(source/'Category.dat'):
            if len(r)>=2: conn.execute('INSERT OR IGNORE INTO category VALUES(?,?)',(r[0].strip(),r[1].strip()))
        for r in rows(source/'Products.dat'):
            try:
                pid,name,desc,qty,price,barcode,level,order=r[:8]
                cat=pid.split('/')[0]
                if not conn.execute('SELECT 1 FROM category WHERE id=?',(cat,)).fetchone(): raise ValueError('missing category')
                conn.execute('INSERT INTO product VALUES(?,?,?,?,?,?,?,?,?)',(pid,cat,name,desc,int(qty),round(float(price)*100),barcode,int(level),int(order)))
            except (ValueError,IndexError) as e: warnings.append(f'Product row skipped: {r!r} ({e})')
        for r in rows(source/'Members.dat'):
            try: conn.execute('INSERT OR IGNORE INTO member(id,name,phone,points) VALUES(?,?,?,?)',(r[1].strip(),r[0].strip(),r[1].strip(),int(r[2])))
            except (ValueError,IndexError) as e: warnings.append(f'Member row skipped: {r!r} ({e})')
        for r in rows(source/'Discounts.dat'):
            try: conn.execute('INSERT OR IGNORE INTO discount VALUES(?,?,?,?,?,?)',(r[0],r[1],r[2] if r[2]!='ALWAYS' else '0001-01-01',-1 if r[3]=='ALWAYS' else int(r[3]),int(float(r[4])),r[5]))
            except (ValueError,IndexError) as e: warnings.append(f'Discount row skipped: {r!r} ({e})')
        for file in source.glob('Vendors*.dat'):
            cat=file.stem.removeprefix('Vendors')
            for i,r in enumerate(rows(file),1):
                if len(r)>=2: conn.execute('INSERT OR IGNORE INTO vendor VALUES(?,?,?,?)',(f'{cat}-{i}',r[0],r[1],cat))
        legacy={}; items=[]
        for r in rows(source/'Transactions.dat'):
            try:
                tid,pid,cust,qty,sold=r[:5]
                if not conn.execute('SELECT 1 FROM product WHERE id=?',(pid,)).fetchone():
                    warnings.append(f'Transaction row references unknown product {pid}; skipped'); continue
                member_id=None if cust.upper()=='PUBLIC' else cust
                if member_id and not conn.execute('SELECT 1 FROM member WHERE id=?',(member_id,)).fetchone():
                    warnings.append(f'Transaction {tid} references unknown member {member_id}; treated as public'); member_id=None
                item=(int(tid),pid,int(qty),sold,member_id)
                if int(tid) not in legacy: legacy[int(tid)]=[]
                legacy[int(tid)].append(item)
            except (ValueError,IndexError) as e: warnings.append(f'Transaction row skipped: {r!r} ({e})')
        for tid, group in sorted(legacy.items()):
            member_id=group[0][4]; sold=group[0][3]
            total=sum(conn.execute('SELECT price_cents FROM product WHERE id=?',(g[1],)).fetchone()[0]*g[2] for g in group)
            conn.execute('INSERT INTO sale(id,member_id,sold_at,subtotal_cents,discount_cents,total_cents,cash_cents) VALUES(?,?,?,?,?,?,?)',(tid,member_id,sold,total,0,total,total))
            for _,pid,qty,_,_ in group: conn.execute('INSERT INTO sale_item VALUES(?,?,?,(SELECT price_cents FROM product WHERE id=?))',(tid,pid,qty,pid))
        return {'status':'migrated','counts':{t:conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ('category','product','member','discount','vendor','sale','sale_item')},'warnings':warnings}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--source',default='../data-sample'); p.add_argument('--database',default='data/pos.sqlite3'); a=p.parse_args()
    print(json.dumps(migrate(a.source,a.database),indent=2))
