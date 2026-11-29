"""Application services and POS business rules."""
from datetime import date

class POSService:
    def __init__(self, database): self.database = database
    def add_category(self, code, name):
        if not code.strip() or not name.strip(): raise ValueError('Category code and name are required')
        with self.database.connect() as db: db.execute('INSERT INTO category(id,name) VALUES(?,?)',(code.strip(),name.strip()))
    def add_member(self, member_id, name, phone, points=0):
        if not member_id.strip() or not name.strip() or not phone.strip() or int(points)<0: raise ValueError('Valid member ID, name, phone and non-negative points are required')
        with self.database.connect() as db: db.execute('INSERT INTO member(id,name,phone,points) VALUES(?,?,?,?)',(member_id.strip(),name.strip(),phone.strip(),int(points)))
    def add_discount(self, code, description, start_date, duration_days, percent, applies_to='A'):
        if not code.strip() or not description.strip() or not 0<=int(percent)<=100: raise ValueError('Valid code, description and percentage from 0 to 100 are required')
        if applies_to not in {'M','A'}: raise ValueError('applies_to must be M or A')
        with self.database.connect() as db: db.execute('INSERT INTO discount VALUES(?,?,?,?,?,?)',(code.strip().upper(),description.strip(),start_date,int(duration_days),int(percent),applies_to))
    def understock(self):
        with self.database.connect() as db: return [dict(r) for r in db.execute('SELECT * FROM product WHERE quantity <= reorder_level ORDER BY category_id,id')]
    def restock(self, product_ids):
        with self.database.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            for pid in product_ids:
                cur=db.execute('UPDATE product SET quantity=quantity+order_quantity WHERE id=?',(pid,))
                if cur.rowcount!=1: raise ValueError(f'Unknown product: {pid}')
    def report(self):
        with self.database.connect() as db:
            return {'sales': [dict(r) for r in db.execute('SELECT id,member_id,sold_at,subtotal_cents,discount_cents,total_cents,points_earned FROM sale ORDER BY id DESC LIMIT 100')],
                    'inventory_value_cents': db.execute('SELECT COALESCE(SUM(quantity*price_cents),0) FROM product').fetchone()[0],
                    'product_count': db.execute('SELECT COUNT(*) FROM product').fetchone()[0],
                    'member_count': db.execute('SELECT COUNT(*) FROM member').fetchone()[0]}
    def best_discount_percent(self, db, member_id):
        member = db.execute('SELECT points FROM member WHERE id=?',(member_id,)).fetchone() if member_id else None
        today=date.today()
        eligible=[]
        for discount in db.execute('SELECT * FROM discount'):
            code=discount['id'].upper()
            if discount['applies_to']=='M' and member is None: continue
            if code=='MEMBER_FIRST' and (member is None or member['points']!=-1): continue
            if code=='MEMBER_SUBSEQ' and (member is None or member['points']==-1): continue
            try: start=date.fromisoformat(discount['start_date'])
            except ValueError: continue
            duration=discount['duration_days']
            if start>today or (duration>=0 and (today-start).days>duration): continue
            eligible.append(int(discount['percent']))
        return max(eligible,default=0)
    def add_product(self, category, name, description, quantity, price, barcode='', reorder_level=0, order_quantity=0):
        if quantity < 0 or price < 0 or reorder_level < 0 or order_quantity < 0: raise ValueError('Numeric product values must be non-negative')
        with self.database.connect() as db:
            row=db.execute('SELECT id FROM category WHERE id=?',(category,)).fetchone()
            if not row: raise ValueError('Unknown category')
            number=db.execute("SELECT COALESCE(MAX(CAST(substr(id,instr(id,'/')+1) AS INTEGER)),0)+1 n FROM product WHERE category_id=?",(category,)).fetchone()['n']
            pid=f'{category}/{number}'
            db.execute('INSERT INTO product VALUES(?,?,?,?,?,?,?,?,?)',(pid,category,name.strip(),description,int(quantity),round(price*100),barcode or None,int(reorder_level),int(order_quantity)))
            return pid
    def checkout(self, items, member_id=None, cash=0, discount_percent=None, points_redeemed=0):
        if not items: raise ValueError('A sale must contain at least one item')
        if (discount_percent is not None and not 0 <= discount_percent <= 100) or cash < 0 or points_redeemed < 0: raise ValueError('Invalid payment or discount')
        with self.database.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            normalized={}
            for pid, qty in items:
                qty=int(qty)
                if qty<=0: raise ValueError('Quantity must be positive')
                normalized[pid]=normalized.get(pid,0)+qty
            rows=[]; subtotal=0
            for pid,qty in normalized.items():
                p=db.execute('SELECT * FROM product WHERE id=?',(pid,)).fetchone()
                if not p: raise ValueError(f'Unknown product: {pid}')
                if p['quantity']<qty: raise ValueError(f'Insufficient stock for {pid}')
                rows.append((p,qty)); subtotal+=p['price_cents']*qty
            if discount_percent is None: discount_percent=self.best_discount_percent(db,member_id)
            discount=round(subtotal*float(discount_percent)/100)
            if member_id:
                m=db.execute('SELECT points FROM member WHERE id=?',(member_id,)).fetchone()
                if not m: raise ValueError('Unknown member')
                if points_redeemed>0 and points_redeemed>m['points']: raise ValueError('Insufficient loyalty points')
            elif points_redeemed: raise ValueError('Public customers cannot redeem points')
            points_redeemed=min(points_redeemed,max(0,(subtotal-discount)//500))
            point_cents=points_redeemed*500
            cash_cents=round(float(cash)*100)
            total=subtotal-discount-point_cents
            if cash_cents<total: raise ValueError('Insufficient payment')
            earned=(subtotal//1000) if member_id else 0
            cur=db.execute('INSERT INTO sale(member_id,sold_at,subtotal_cents,discount_cents,total_cents,cash_cents,points_redeemed,points_earned) VALUES(?,?,?,?,?,?,?,?)',(member_id,date.today().isoformat(),subtotal,discount,subtotal-discount,cash_cents,points_redeemed,earned))
            sid=cur.lastrowid
            for p,qty in rows:
                db.execute('INSERT INTO sale_item VALUES(?,?,?,?)',(sid,p['id'],qty,p['price_cents']))
                db.execute('UPDATE product SET quantity=quantity-? WHERE id=?',(qty,p['id']))
            if member_id:
                if m['points'] < 0: db.execute('UPDATE member SET points=? WHERE id=?',(earned,member_id))
                else: db.execute('UPDATE member SET points=points-?+? WHERE id=?',(points_redeemed,earned,member_id))
            return {'sale_id':sid,'subtotal_cents':subtotal,'discount_cents':discount,'total_cents':subtotal-discount,'points_value_cents':point_cents,'cash_due_cents':total,'change_cents':cash_cents-total,'points_earned':earned}
