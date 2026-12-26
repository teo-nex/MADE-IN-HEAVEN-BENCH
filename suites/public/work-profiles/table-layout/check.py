import click.formatting as old
import click._table_layout as new
for name in ('measure_table', 'iter_rows'):
    assert getattr(old,name) is getattr(new,name)
