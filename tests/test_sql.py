import pytest
from app.sql_agent import validate_sql
@pytest.mark.parametrize('sql',['DELETE FROM sales','SELECT * FROM chat_history','SELECT * FROM sales; DROP TABLE sales','SELECT pg_sleep(10)','SELECT * FROM public.sales'])
def test_reject(sql):
    with pytest.raises(ValueError): validate_sql(sql)
def test_select(): assert 'LIMIT 100' in validate_sql('SELECT SUM(amount) FROM sales')
