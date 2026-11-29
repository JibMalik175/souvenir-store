"""Presentation adapter: JSON API and compact browser UI using the standard library."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from .database import Database
from .repositories import Repository
from .services import POSService

PAGE='''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Souvenir Store POS</title>
<style>body{font:16px system-ui;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#172b3a}h1{color:#064e64}section{margin:2rem 0}table{border-collapse:collapse;width:100%}td,th{padding:.55rem;border-bottom:1px solid #ccd6dc;text-align:left}button{padding:.55rem 1rem;background:#075b70;color:white;border:0;border-radius:4px}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem}input{padding:.5rem}</style>
<h1>Souvenir Store POS</h1><p>Inventory, members, and completed sales</p><div id="msg"></div><section><h2>Checkout</h2><div class="grid"><label>Product ID <input id="pid" placeholder="CLO/1"></label><label>Quantity <input id="qty" type="number" value="1" min="1"></label><label>Member ID <input id="member" placeholder="optional"></label></div><p><label>Cash received $<input id="cash" type="number" min="0" step=".01"></label> <button onclick="checkout()">Complete sale</button></p></section>
<section><h2>Products</h2><table id="products"></table></section><section><h2>Recent sales</h2><table id="sales"></table></section>
<script>async function load(){for(const [url,id,cols] of [['/api/products','products',['id','name','quantity','price_cents']],['/api/sales','sales',['id','member_id','sold_at','total_cents']]]){let x=await fetch(url).then(r=>r.json());document.querySelector('#'+id).innerHTML='<tr>'+cols.map(c=>'<th>'+c+'</th>').join('')+'</tr>'+x.map(o=>'<tr>'+cols.map(c=>'<td>'+((c==='price_cents'||c==='total_cents')?'$'+(o[c]/100).toFixed(2):(o[c]??''))+'</td>').join('')+'</tr>').join('')}}async function checkout(){let r=await fetch('/api/checkout',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({items:[[document.querySelector('#pid').value,+document.querySelector('#qty').value]],member_id:document.querySelector('#member').value||null,cash:+document.querySelector('#cash').value})});let j=await r.json();document.querySelector('#msg').textContent=r.ok?'Sale '+j.sale_id+' total $'+(j.cash_due_cents/100).toFixed(2):(j.error||'Failed');load()}load();</script>'''

class Handler(BaseHTTPRequestHandler):
    db=None
    def respond(self, obj, status=200):
        data=json.dumps(obj).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        route=urlparse(self.path).path
        if route=='/':
            b=PAGE.encode(); self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b); return
        if route=='/api/understock': return self.respond(POSService(self.db).understock())
        if route=='/api/reports': return self.respond(POSService(self.db).report())
        table={'/api/products':'product','/api/categories':'category','/api/members':'member','/api/discounts':'discount','/api/vendors':'vendor','/api/sales':'sale','/api/sale-items':'sale_item'}.get(route)
        if table: return self.respond(Repository(self.db).all(table))
        return self.respond({'error':'not found'},404)
    def do_POST(self):
        try:
            body=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))) or b'{}')
            if self.path=='/api/checkout': return self.respond(POSService(self.db).checkout(body.get('items',[]),body.get('member_id'),body.get('cash',0),body.get('discount_percent'),body.get('points_redeemed',0)),201)
            if self.path=='/api/categories': POSService(self.db).add_category(body['id'],body['name']); return self.respond({'created':True},201)
            if self.path=='/api/members': POSService(self.db).add_member(body['id'],body['name'],body['phone'],body.get('points',0)); return self.respond({'created':True},201)
            if self.path=='/api/discounts': POSService(self.db).add_discount(body['id'],body['description'],body.get('start_date','0001-01-01'),body.get('duration_days',-1),body['percent'],body.get('applies_to','A')); return self.respond({'created':True},201)
            if self.path=='/api/restock': POSService(self.db).restock(body.get('product_ids',[])); return self.respond({'restocked':body.get('product_ids',[])},200)
            if self.path=='/api/products':
                pid=POSService(self.db).add_product(body['category_id'],body['name'],body.get('description',''),int(body['quantity']),float(body['price']),body.get('barcode',''),int(body.get('reorder_level',0)),int(body.get('order_quantity',0))); return self.respond({'id':pid},201)
            return self.respond({'error':'not found'},404)
        except (ValueError,KeyError,TypeError) as e: return self.respond({'error':str(e)},400)

def serve(database='data/pos.sqlite3',host='127.0.0.1',port=8000):
    db=Database(database); db.initialize(); Handler.db=db
    print(f'POS available at http://{host}:{port} (Ctrl+C to stop)')
    ThreadingHTTPServer((host,port),Handler).serve_forever()
if __name__=='__main__': serve()
