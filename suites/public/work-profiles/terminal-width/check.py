import click._compat as old
import click._terminal_width as new
for name in ('strip_ansi', 'term_len'):
    assert getattr(old,name) is getattr(new,name)
