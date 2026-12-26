"""Refactor the entire unchanged Click 8.2.1 source package from the catalog archive."""
import ast
import hashlib
import os
import tarfile
from pathlib import Path
CASES={'table-layout':('formatting','_table_layout',('measure_table','iter_rows')),
       'option-tokens':('parser','_option_tokens',('_split_opt','_normalize_opt')),
       'terminal-width':('_compat','_terminal_width',('strip_ansi','term_len'))}
DIGEST='27c491cc05d968d271d5a1db13e3b5a184636d9d930f148c50b038f0d0646202'
def fixture(n,p):
    archive=Path(os.environ.get('CLICK_FIXTURE',str(Path(__file__).resolve().parents[1]/'click-5bugs-bench/click-8.2.1.tar.gz')))
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==DIGEST
    with tarfile.open(archive) as t:
        for member in t.getmembers():
            prefix='click-8.2.1/src/'
            if member.isfile() and member.name.startswith(prefix+'click/'):
                target=p/member.name.removeprefix(prefix);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(t.extractfile(member).read())
        (p/'LICENSE.txt').write_bytes(t.extractfile('click-8.2.1/LICENSE.txt').read())
    old,new,names=CASES[n];(p/f'click/{new}.py').write_text('# Reserved for the extracted implementation.\n')
    return f'Refactor the pinned Click package. Move the implementations of {", ".join(names)} from click.{old} into click.{new}. Preserve the old import locations as re-exports of the exact same functions, signatures, lazy behavior and CLI behavior. Move private dependencies if needed without circular imports. Only edit click/{old}.py and click/{new}.py.'
def public(n):
    old,new,names=CASES[n]
    return f'import click.{old} as old\nimport click.{new} as new\nfor name in {names!r}:\n    assert getattr(old,name) is getattr(new,name)\n'
def hidden(n):
    old,new,names=CASES[n]
    body={'table-layout':"""from click import HelpFormatter
assert new.measure_table(iter([('a','bbbb'),('\\x1b[31mred\\x1b[0m','')]))==(3,4)
assert new.measure_table([])==()
assert list(new.iter_rows(iter([('a',),('a','b','c')]),2))==[('a',''),('a','b','c')]
f=HelpFormatter();f.write_dl([('one','alpha'),('two','bravo')]);assert 'alpha' in f.getvalue()
""",'option-tokens':"""from types import SimpleNamespace
for token,expected in [('',('','')),('--',('--','')),('/Flag',('/','Flag')),('-X',('-','X')),('Ab',('','Ab')),('++foo',('++','foo'))]:
    assert new._split_opt(token)==expected
    assert new._normalize_opt(token,None)==token
    assert new._normalize_opt(token,SimpleNamespace(token_normalize_func=str.lower))==expected[0]+expected[1].lower()
""",'terminal-width':"""samples=[('', ''),('plain','plain'),('\\x1b[36mhello\\x1b[0m','hello'),('a\\x1b[?25lb','ab'),('中','中')]
for inp,expected in samples:
    assert new.strip_ansi(inp)==expected and new.term_len(inp)==len(expected)
from click import style,unstyle
assert unstyle(style('ok',fg='green'))=='ok'
"""}[n]
    return public(n)+f'for name in {names!r}:\n    assert getattr(new,name).__module__==new.__name__\n'+body+"""from click.testing import CliRunner
import click
@click.command()
@click.option('--tag')
def cmd(tag):
    click.echo(tag)
assert CliRunner().invoke(cmd,['--tag','abc']).output=='abc\\n'
assert CliRunner().invoke(cmd,['--help']).exit_code==0
"""
def oracle(n,p):
    old,new,funcs=CASES[n];path=p/f'click/{old}.py';s=path.read_text();tree=ast.parse(s);lines=s.splitlines(keepends=True)
    found=[x for x in tree.body if getattr(x,'name','') in funcs]
    intro='from __future__ import annotations\n'
    if n=='table-layout':intro+='import collections.abc as cabc\nfrom ._compat import term_len\n'
    if n=='option-tokens':intro+='from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from .core import Context\n'
    if n=='terminal-width':
        intro+='import re\n';found.insert(0,next(x for x in tree.body if isinstance(x,ast.Assign) and getattr(x.targets[0],'id',None)=='_ansi_re'))
    (p/f'click/{new}.py').write_text(intro+'\n'.join(ast.get_source_segment(s,x) for x in found)+'\n')
    for x in sorted(found,key=lambda v:v.lineno,reverse=True):lines[x.lineno-1:x.end_lineno]=[('from .'+new+' import '+', '.join(funcs)+'\n') if x==found[0] else '']
    path.write_text(''.join(lines))
