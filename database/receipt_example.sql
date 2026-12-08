-- Контрольный пример. psql -v ON_ERROR_STOP=1 -f database/receipt_example.sql
-- Запускать на отдельной восстановленной учебной базе PostgreSQL.
BEGIN;
CREATE TEMP TABLE example_ids (category_id bigint, product_id bigint, sale_id bigint) ON COMMIT DROP;
WITH c AS (
    INSERT INTO sales_category (name) VALUES ('Контрольная категория ' || txid_current()) RETURNING id
), p AS (
    INSERT INTO sales_product (category_id, name, price, is_active)
    SELECT id, 'Контрольная порция', 105.00, true FROM c RETURNING id, category_id
), s AS (
    INSERT INTO sales_sale (created_at, request_id, cashier_id)
    VALUES (CURRENT_TIMESTAMP, gen_random_uuid(), NULL) RETURNING id
)
INSERT INTO example_ids SELECT p.category_id, p.id, s.id FROM p CROSS JOIN s;
INSERT INTO sales_stockbalance (product_id, quantity) SELECT product_id, 6 FROM example_ids;
WITH line AS (
    INSERT INTO sales_saleline (sale_id, product_id, quantity, unit_price)
    SELECT sale_id, product_id, 2, 105.00 FROM example_ids RETURNING id, product_id, quantity
)
INSERT INTO sales_stockmovement (request_id, product_id, quantity, created_at, kind, sale_line_id)
SELECT gen_random_uuid(), product_id, quantity, CURRENT_TIMESTAMP, 'sale', id FROM line;
UPDATE sales_stockbalance SET quantity = quantity - 2
WHERE product_id = (SELECT product_id FROM example_ids);

-- 1. Сколько порций отпущено и какова сумма чека?
SELECT s.id, SUM(l.quantity) AS portions, SUM(l.quantity * l.unit_price) AS total
FROM sales_sale s JOIN sales_saleline l ON l.sale_id = s.id
WHERE s.id = (SELECT sale_id FROM example_ids) GROUP BY s.id;

-- 2. Как распределяется выручка по категориям?
SELECT c.name, SUM(l.quantity * l.unit_price) AS revenue
FROM sales_saleline l JOIN sales_product p ON p.id = l.product_id
JOIN sales_category c ON c.id = p.category_id
WHERE l.sale_id = (SELECT sale_id FROM example_ids) GROUP BY c.id, c.name;

-- 3. Сколько порций списано по движению и сколько осталось?
SELECT p.name, SUM(m.quantity) AS issued, b.quantity AS remaining
FROM sales_product p JOIN sales_stockmovement m ON m.product_id = p.id AND m.kind = 'sale'
JOIN sales_stockbalance b ON b.product_id = p.id
WHERE p.id = (SELECT product_id FROM example_ids) GROUP BY p.id, p.name, b.quantity;
ROLLBACK;
