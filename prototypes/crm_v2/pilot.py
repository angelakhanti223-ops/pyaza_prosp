"""Offline simulation only. All amounts in kopecks, dates ISO local calendar dates."""
import sqlite3
from datetime import date, timedelta
from pathlib import Path

def new_db():
    db=sqlite3.connect(':memory:')
    db.executescript(Path(__file__).with_name('schema.sql').read_text())
    return db

def payment(db, event, sale, payer, recipient, amount, posted):
    record=(event,sale,payer,recipient,amount,posted)
    old=db.execute('SELECT * FROM payment WHERE event_id=?',(event,)).fetchone()
    if old:
        if old==record:
            return False
        if old[:-1]==record[:-1] and old[-1] is None and posted:
            db.execute('UPDATE payment SET posted_on=? WHERE event_id=?',(posted,event))
            return True
        raise ValueError('Conflicting payment')
    db.execute('INSERT INTO payment VALUES(?,?,?,?,?,?)',record)
    return True

def forecast(db, month, employee='E', owner='A'):
    if employee==owner:
        raise ValueError('Two different roles required')
    totals={employee:0,owner:0}
    for seller,margin in db.execute("""SELECT seller,price-net FROM sale s
            JOIN paid p ON s.id=p.sale_id JOIN booking b ON b.sale_id=s.id
            WHERE substr(full_date,1,7)=?""",(month,)):
        if seller in totals:
            if margin<0:
                raise ValueError('Review loss manually')
            totals[seller]+=margin
    personal=totals[employee]
    rate=17 if personal>=15_000_000 else 15
    # Individual agreement for E only. Round each monthly component half up.
    bonus=(totals[owner]*3+50)//100 if employee=='E' else 0
    if employee!='E':
        raise ValueError('No personal agreement configured')
    return personal,rate,3_000_000+(personal*rate+50)//100+bonus

def queue(db, today):
    end=(date.fromisoformat(today)+timedelta(days=7)).isoformat()
    return db.execute("SELECT id,due,remaining FROM open_supplier WHERE due<=? ORDER BY due,id",(end,)).fetchall()
