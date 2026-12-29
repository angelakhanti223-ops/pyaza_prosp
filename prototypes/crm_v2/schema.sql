PRAGMA foreign_keys = ON;
CREATE TABLE sale (
 id INTEGER PRIMARY KEY, lead_ref TEXT NOT NULL, seller TEXT NOT NULL, assignee TEXT NOT NULL,
 price INTEGER NOT NULL CHECK(price>0), net INTEGER NOT NULL CHECK(net>=0),
 contract_source TEXT NOT NULL, tour_office_ref TEXT, signed_on TEXT NOT NULL
) STRICT;
CREATE TABLE booking (
 sale_id INTEGER PRIMARY KEY REFERENCES sale, operator_ref TEXT NOT NULL,
 channel TEXT NOT NULL CHECK(channel IN ('direct','cb')), reservation TEXT NOT NULL,
 due TEXT NOT NULL, UNIQUE(operator_ref,reservation)
) STRICT;
CREATE TABLE payment (
 event_id TEXT PRIMARY KEY, sale_id INTEGER NOT NULL REFERENCES sale,
 payer TEXT NOT NULL CHECK(payer IN ('tourist','agency')),
 recipient TEXT NOT NULL CHECK(recipient IN ('agency','cb','operator')),
 amount INTEGER NOT NULL CHECK(amount>0), posted_on TEXT,
 CHECK(payer<>recipient)
) STRICT;
-- A confirmed direct payment can settle both obligations. Each allocation
-- requires explicit evidence. No supplier credit inferred from the recipient.
CREATE TABLE supplier_credit (
 event_id TEXT PRIMARY KEY REFERENCES payment, amount INTEGER NOT NULL CHECK(amount>0), evidence TEXT NOT NULL CHECK(length(trim(evidence))>0)
) STRICT;
CREATE TRIGGER validate_credit BEFORE INSERT ON supplier_credit
 WHEN NOT EXISTS(SELECT 1 FROM payment WHERE event_id=NEW.event_id AND posted_on IS NOT NULL AND recipient<>'agency' AND amount>=NEW.amount)
 BEGIN SELECT RAISE(ABORT,'Unverified supplier payment'); END;
CREATE VIEW paid AS
 WITH stages AS (
 SELECT sale_id, posted_on, sum(amount) OVER(PARTITION BY sale_id ORDER BY posted_on,event_id) total
 FROM payment WHERE payer='tourist' AND posted_on IS NOT NULL)
 SELECT sale_id, min(posted_on) full_date FROM stages JOIN sale ON sale.id=sale_id WHERE total>=price GROUP BY sale_id;
CREATE VIEW open_supplier AS
 SELECT s.id, b.due, s.net-coalesce(sum(c.amount),0) remaining FROM sale s JOIN booking b ON b.sale_id=s.id
 LEFT JOIN payment p ON p.sale_id=s.id LEFT JOIN supplier_credit c ON c.event_id=p.event_id
 GROUP BY s.id HAVING s.net>coalesce(sum(c.amount),0);
