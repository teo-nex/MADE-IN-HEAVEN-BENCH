import click.parser as old
import click._option_tokens as new
for name in ('_split_opt', '_normalize_opt'):
    assert getattr(old,name) is getattr(new,name)
