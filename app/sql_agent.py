import os, psycopg, sqlglot
from sqlglot import exp
from psycopg.rows import dict_row
SCHEMA='employees(id, name, department, salary); sales(id, region, amount, sale_date)'
def validate_sql(sql):
    trees=sqlglot.parse(sql,read='postgres')
    if len(trees)!=1 or not isinstance(trees[0],exp.Select): raise ValueError('Only one SELECT allowed')
    tree=trees[0]
    forbidden=(exp.Insert,exp.Update,exp.Delete,exp.Create,exp.Drop,exp.Command,exp.Into,exp.Lock)
    if any(isinstance(n,forbidden) for n in tree.walk()): raise ValueError('Unsafe SQL')
    if any(t.name not in {'employees','sales'} or t.db or t.catalog for t in tree.find_all(exp.Table)): raise ValueError('Table not allowed')
    allowed={'COUNT','SUM','AVG','MIN','MAX','ROUND','LOWER','UPPER','COALESCE','DATE_TRUNC'}
    for f in tree.find_all(exp.Func):
        name=f.name.upper() if isinstance(f,exp.Anonymous) else f.sql_name().upper()
        if name not in allowed: raise ValueError('Function not allowed: '+name)
    return tree.limit(100).sql(dialect='postgres')
def execute(sql):
    safe=validate_sql(sql)
    with psycopg.connect(os.environ['READONLY_DATABASE_URL'],row_factory=dict_row) as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        conn.execute("SET LOCAL statement_timeout = '3000ms'")
        return conn.execute(safe).fetchall()
