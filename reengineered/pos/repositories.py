"""Repository layer: parameterized SQL only; business rules live in services."""
class Repository:
    def __init__(self, database): self.database = database
    def all(self, table):
        if table not in {'category','product','member','discount','vendor','sale','sale_item'}: raise ValueError('Unknown table')
        with self.database.connect() as db: return [dict(r) for r in db.execute(f'SELECT * FROM {table} ORDER BY 1')]
    def execute(self, sql, args=()):
        with self.database.connect() as db:
            cur = db.execute(sql, args)
            return cur.lastrowid
