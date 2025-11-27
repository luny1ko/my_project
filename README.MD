
pip install fastapi uvicorn jinja2 python-multipart psycopg2-binary

uvicorn main:app --reload --host 127.0.0.1 --port 8000 

ЕСЛИ НГЕ БУДЕТ СОЗДАВАТЬСЯ ЗАКАЗ ТО В ПОСТГРЕ ВВЕСТИ ЭТО:
-- Обновляем счетчик для таблицы Order
-- (Берем максимальный Id из таблицы и устанавливаем счетчик на это число)
SELECT setval('"Order_Id_seq"', (SELECT MAX("Id") FROM "Order"));

-- Обновляем счетчик для OrderService (на всякий случай, там та же беда будет)
SELECT setval('"OrderService_Id_seq"', (SELECT MAX("Id") FROM "OrderService"));

-- Если загружал Клиентов и Услуги через CSV, лучше и их обновить:
SELECT setval('"Client_Id_seq"', (SELECT MAX("Id") FROM "Client"));
SELECT setval('"Service_Id_seq"', (SELECT MAX("Id") FROM "Service"));
