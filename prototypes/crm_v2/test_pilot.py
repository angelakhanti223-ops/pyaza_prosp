import unittest
import sqlite3
from pilot import new_db,payment,forecast,queue

class Pilot(unittest.TestCase):
    def setUp(self):
        self.db=new_db()
        self.addCleanup(self.db.close)
        self.sale(1,'E',40000)

    def sale(self,i,who,margin):
        self.db.execute("INSERT INTO sale VALUES(?,?,?,'substitute',30000000,?,'TourOffice',?,'2027-01-01')",
                        (i,str(i),who,30000000-margin*100,str(i)))
        self.db.execute("INSERT INTO booking VALUES(?,'op','direct',?,'2027-02-12')",(i,str(i)))

    def pay(self,i,amount=30000000):
        payment(self.db,str(i),i,'tourist','agency',amount,'2027-02-01')

    def test_partial_and_month(self):
        payment(self.db,'x',1,'tourist','agency',15000000,'2027-01-01')
        self.pay(1,15000000)
        self.assertEqual(forecast(self.db,'2027-01'),(0,15,3000000))
        self.assertEqual(forecast(self.db,'2027-02'),(4000000,15,3600000))

    def test_duplicate(self):
        self.pay(1,15000000)
        self.pay(1,15000000)
        self.assertEqual(forecast(self.db,'2027-02')[0],0)
        with self.assertRaises(ValueError):
            self.pay(1)

    def test_bonus_only_owner(self):
        self.sale(2,'A',200000)
        self.sale(3,'another',100000)
        for i in (1,2,3):
            self.pay(i)
        self.assertEqual(forecast(self.db,'2027-02'),(4000000,15,4200000))

    def test_threshold(self):
        self.sale(2,'E',110000)
        self.pay(1)
        self.pay(2)
        self.assertEqual(forecast(self.db,'2027-02'),(15000000,17,5550000))
        self.sale(3,'E',10000)
        self.pay(3)
        self.assertEqual(forecast(self.db,'2027-02'),(16000000,17,5720000))

    def test_direct_credit(self):
        self.db.execute("UPDATE booking SET channel='cb'")
        args=(self.db,'cb',1,'tourist','cb',30000000)
        payment(*args,None)
        self.assertEqual(forecast(self.db,'2027-02')[0],0)
        credit="INSERT INTO supplier_credit VALUES('cb',26000000,'confirmation')"
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(credit)
        payment(*args,'2027-02-01')
        self.assertEqual(forecast(self.db,'2027-02')[0],4000000)
        self.assertFalse(queue(self.db,'2027-02-04'))
        self.assertEqual(queue(self.db,'2027-02-05'),[(1,'2027-02-12',26000000)])
        self.db.execute(credit)
        self.assertFalse(queue(self.db,'2027-02-05'))

    def test_supplier_only(self):
        payment(self.db,'to',1,'agency','operator',26000000,'2027-02-01')
        self.db.execute("INSERT INTO supplier_credit VALUES('to',26000000,'bill')")
        self.assertEqual(forecast(self.db,'2027-02')[0],0)
        self.assertFalse(queue(self.db,'2027-02-05'))
