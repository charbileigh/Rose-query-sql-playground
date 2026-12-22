const SEED = `
PRAGMA foreign_keys=ON;
CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT, joined_on TEXT);
CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT, price REAL NOT NULL, stock INTEGER);
CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), ordered_on TEXT, status TEXT);
CREATE TABLE order_items (id INTEGER PRIMARY KEY, order_id INTEGER REFERENCES orders(id), product_id INTEGER REFERENCES products(id), quantity INTEGER, unit_price REAL);
INSERT INTO customers VALUES (1,'Lerato Molefe','Johannesburg','2026-01-12'),(2,'Aisha Patel','Cape Town','2026-02-03'),(3,'Sipho Dlamini','Durban','2026-02-14'),(4,'Mia Jacobs','Cape Town','2026-03-01'),(5,'Thabo Mokoena','Pretoria','2026-03-19'),(6,'Zoe Daniels','Johannesburg','2026-04-02'),(7,'Noor Adams','Cape Town','2026-04-14'),(8,'Alex Smith','Durban','2026-05-07');
INSERT INTO products VALUES (1,'Rose notebook','Stationery',89,42),(2,'Everyday tote','Accessories',180,25),(3,'Ceramic mug','Home',145,18),(4,'Desk lamp','Home',450,9),(5,'Gel pen set','Stationery',65,60),(6,'Linen journal','Stationery',220,16),(7,'Canvas pouch','Accessories',120,30),(8,'Glass vase','Home',320,7),(9,'Bookmark set','Stationery',45,50),(10,'Cotton throw','Home',590,6),
(11,'Tea towel','Home',79,3);
INSERT INTO orders VALUES (1,1,'2026-06-02','Delivered'),(2,2,'2026-06-04','Delivered'),(3,3,'2026-06-08','Shipped'),(4,1,'2026-06-11','Delivered'),(5,4,'2026-06-15','Processing'),(6,5,'2026-06-18','Delivered'),(7,6,'2026-06-21','Cancelled'),(8,2,'2026-07-01','Delivered'),(9,7,'2026-07-03','Shipped'),(10,3,'2026-07-06','Processing'),(11,5,'2026-07-09','Delivered'),(12,4,'2026-07-12','Shipped');
INSERT INTO order_items VALUES (1,1,1,2,89),(2,1,5,1,65),(3,2,4,1,450),(4,2,3,2,145),(5,3,2,1,180),(6,4,6,1,220),(7,4,9,3,45),(8,5,10,1,590),(9,6,7,2,120),(10,6,1,1,89),(11,7,8,1,320),(12,8,3,1,145),(13,8,5,2,65),(14,9,2,2,180),(15,10,6,1,220),(16,11,4,1,450),(17,11,9,2,45),(18,12,8,1,320);
`;
