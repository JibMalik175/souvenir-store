import tempfile, unittest
from pathlib import Path
from pos.database import Database
from pos.services import POSService
from pos.migrate import migrate

class POSServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.db=Database(Path(self.tmp.name)/'pos.db'); self.db.initialize()
        with self.db.connect() as c:
            c.execute("INSERT INTO category VALUES('CLO','Clothing')")
            c.execute("INSERT INTO member VALUES('M1','Member','555',100)")
            c.execute("INSERT INTO product VALUES('CLO/1','CLO','Shirt','Test',5,1000,'123',1,3)")
        self.service=POSService(self.db)
    def tearDown(self): self.tmp.cleanup()
    def test_checkout_deducts_stock_and_awards_points(self):
        result=self.service.checkout([('CLO/1',2)],'M1',20)
        self.assertEqual(result['cash_due_cents'],2000)
        with self.db.connect() as c:
            self.assertEqual(c.execute("SELECT quantity FROM product WHERE id='CLO/1'").fetchone()[0],3)
            self.assertEqual(c.execute("SELECT points FROM member WHERE id='M1'").fetchone()[0],102)
    def test_rejects_insufficient_stock_without_partial_changes(self):
        with self.assertRaisesRegex(ValueError,'Insufficient stock'): self.service.checkout([('CLO/1',6)],cash=100)
        with self.db.connect() as c: self.assertEqual(c.execute("SELECT quantity FROM product").fetchone()[0],5)
    def test_checkout_rolls_back_insufficient_payment(self):
        with self.assertRaisesRegex(ValueError,'Insufficient payment'): self.service.checkout([('CLO/1',1)],cash=1)
        with self.db.connect() as c: self.assertEqual(c.execute("SELECT quantity FROM product").fetchone()[0],5)
    def test_duplicate_items_combine(self):
        self.service.checkout([('CLO/1',1),('CLO/1',2)],cash=30)
        with self.db.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM sale_item').fetchone()[0],1)
            self.assertEqual(c.execute('SELECT quantity FROM sale_item').fetchone()[0],3)
    def test_member_points_redemption_is_atomic(self):
        self.service.checkout([('CLO/1',1)],'M1',5,points_redeemed=1)
        with self.db.connect() as c: self.assertEqual(c.execute("SELECT points FROM member WHERE id='M1'").fetchone()[0],100)
    def test_redemption_is_capped_to_amount_due(self):
        result=self.service.checkout([('CLO/1',1)],'M1',0,points_redeemed=100)
        self.assertEqual(result['cash_due_cents'],0)
        with self.db.connect() as c: self.assertEqual(c.execute("SELECT points FROM member WHERE id='M1'").fetchone()[0],99)
    def test_understock_report_and_restock(self):
        with self.db.connect() as c: c.execute("UPDATE product SET quantity=1 WHERE id='CLO/1'")
        self.assertEqual([p['id'] for p in self.service.understock()],['CLO/1'])
        self.service.restock(['CLO/1'])
        with self.db.connect() as c: self.assertEqual(c.execute("SELECT quantity FROM product WHERE id='CLO/1'").fetchone()[0],4)
    def test_add_member_and_discount_validates_constraints(self):
        self.service.add_member('M2','New Member','555-2')
        self.service.add_discount('SALE','Sale','0001-01-01',-1,10,'A')
        with self.db.connect() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM member WHERE id='M2'").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT percent FROM discount WHERE id='SALE'").fetchone()[0],10)
    def test_product_ids_use_max_suffix_after_deletion(self):
        with self.db.connect() as c:
            c.execute("INSERT INTO product VALUES('CLO/3','CLO','Old','',1,100,'789',0,0)")
            c.execute("DELETE FROM product WHERE id='CLO/1'")
        pid=self.service.add_product('CLO','New','',2,3.25)
        self.assertEqual(pid,'CLO/4')
    def test_checkout_uses_highest_eligible_discount_and_initializes_first_purchase_points(self):
        with self.db.connect() as c:
            c.execute("INSERT INTO member VALUES('M2','First Timer','555-2',-1)")
        self.service.add_discount('MEMBER_FIRST','First purchase','0001-01-01',-1,15,'M')
        self.service.add_discount('SPECIAL','Member special','0001-01-01',-1,20,'M')
        self.service.add_discount('PUBLIC','Public sale','0001-01-01',-1,10,'A')
        result=self.service.checkout([('CLO/1',1)],'M2',8)
        self.assertEqual(result['discount_cents'],200)
        self.assertEqual(result['cash_due_cents'],800)
        with self.db.connect() as c: self.assertEqual(c.execute("SELECT points FROM member WHERE id='M2'").fetchone()[0],1)

class MigrationTests(unittest.TestCase):
    def test_migration_imports_supplied_legacy_assets(self):
        root=Path(__file__).resolve().parents[2]; target=Path(tempfile.mkdtemp())/'migrated.db'
        result=migrate(root/'data-sample',target)
        self.assertEqual(result['status'],'migrated')
        self.assertGreater(result['counts']['product'],0)
        self.assertGreater(result['counts']['sale'],0)
        # Re-running does not duplicate data.
        again=migrate(root/'data-sample',target)
        self.assertEqual(again['status'],'skipped')

if __name__=='__main__': unittest.main()
