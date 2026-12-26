#!/usr/bin/env python3
"""Click 8.2.1 5-regression benchmark: prepare, grade (437 tests), and self-test."""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARBALL = HERE / "click-8.2.1.tar.gz"

BASE_SUITE = [
    "tests/test_arguments.py",
    "tests/test_basic.py",
    "tests/test_command_decorators.py",
    "tests/test_context.py",
    "tests/test_defaults.py",
    "tests/test_formatting.py",
    "tests/test_options.py",
    "tests/test_parser.py",
    "tests/test_testing.py",
    "tests/test_types.py",
]

BUGS = [
    (
        "bug1_empty",
        "src/click/core.py",
        "if value is None:\n            value = self.value_from_envvar(ctx)",
        'if value is None or value == "":\n            value = self.value_from_envvar(ctx)',
        '''import click
import pytest
from click.testing import CliRunner

@click.command()
@click.option("--label", envvar="APP_LABEL", default="normal")
def app(label):
    click.echo(repr(label))

@pytest.mark.parametrize("args,env,expected", [
    (["--label", ""], {"APP_LABEL": "env"}, "''"),
    ([], {"APP_LABEL": "env"}, "'env'"),
    ([], {}, "'normal'"),
    (["--label", "explicit"], {"APP_LABEL": "env"}, "'explicit'"),
])
def test_empty_option(args, env, expected):
    res = CliRunner().invoke(app, args, env=env)
    assert res.exit_code == 0, res.output
    assert res.output.strip() == expected
''',
    ),
    (
        "bug2_context",
        "src/click/core.py",
        "token_normalize_func = parent.token_normalize_func",
        "token_normalize_func = None",
        '''import click
import pytest
from click.testing import CliRunner

@click.group(context_settings={"token_normalize_func": str.casefold})
def app():
    pass

@app.group()
def inner():
    pass

@inner.command()
@click.argument("kind", type=click.Choice(["Straße", "Blue"]))
def choose(kind):
    click.echo(kind)

@inner.command(context_settings={"token_normalize_func": lambda value: value})
@click.argument("kind", type=click.Choice(["Blue"]))
def exact(kind):
    click.echo(kind)

@pytest.mark.parametrize("arguments,code,text", [
    (["inner", "choose", "STRASSE"], 0, "Straße"),
    (["inner", "CHOOSE", "Blue"], 0, "Blue"),
    (["INNER", "choose", "blue"], 0, "Blue"),
    (["inner", "exact", "blue"], 2, "Invalid value"),
    (["inner", "exact", "Blue"], 0, "Blue"),
    (["inner", "choose", "green"], 2, "Invalid value"),
])
def test_nested_resolution(arguments, code, text):
    res = CliRunner().invoke(app, arguments)
    assert res.exit_code == code, res.output
    assert text in res.output
''',
    ),
    (
        "bug3_choice",
        "src/click/types.py",
        "normed_value = normed_value.casefold()",
        "normed_value = normed_value.lower()",
        '''import click
import pytest
from click.testing import CliRunner

@click.command()
@click.argument("choice", type=click.Choice(["Straße", "Blue", "İzmir"], case_sensitive=False))
def app(choice):
    click.echo(choice)

@pytest.mark.parametrize("argument,expected", [
    ("STRASSE", "Straße"), ("straße", "Straße"), ("Straße", "Straße"),
    ("BLUE", "Blue"), ("bLuE", "Blue"), ("i\\u0307zmir", "İzmir"),
])
def test_choice_unicode(argument, expected):
    res = CliRunner().invoke(app, [argument])
    assert res.exit_code == 0, res.output
    assert res.output.strip() == expected
''',
    ),
    (
        "bug4_option",
        "src/click/parser.py",
        'return f"{prefix}{ctx.token_normalize_func(opt)}"',
        'return f"{prefix}{opt}"',
        '''import click
import pytest
from click.testing import CliRunner

@click.command(context_settings={"token_normalize_func": lambda name: name.lower().replace("_", "-")})
@click.option("--file-name", "-F", required=True)
def app(file_name):
    click.echo(file_name)

@pytest.mark.parametrize("argument", ["--FILE_NAME", "--file-name", "--File_Name", "-F", "-f", "--FILE-NAME"])
def test_option_normalizer(argument):
    res = CliRunner().invoke(app, [argument, "value"])
    assert res.exit_code == 0, res.output
    assert res.output.strip() == "value"
''',
    ),
    (
        "bug5_help_wrap",
        "src/click/formatting.py",
        '        if buf[0].strip() == "\\b":\n            p.append((indent or 0, True, "\\n".join(buf[1:])))',
        '        if buf[0].strip() == "\\b":\n            p.append((indent or 0, False, "\\n".join(buf[1:])))',
        '''import click
from click.formatting import HelpFormatter, wrap_text
from click.testing import CliRunner

def test_wrap_text_literal_block():
    text = "First para.\\n\\n\\b\\nalpha\\nbeta\\ngamma\\n\\nLast para."
    out = wrap_text(text, width=60, preserve_paragraphs=True)
    assert "alpha\\nbeta\\ngamma" in out

def test_wrap_text_indented_literal_block():
    text = "Header\\n\\n  \\b\\nitem 1\\nitem 2"
    out = wrap_text(text, width=60, preserve_paragraphs=True)
    assert "  item 1\\n  item 2" in out

def test_formatter_write_text_literal():
    fmt = HelpFormatter(width=50)
    fmt.indent()
    fmt.write_text("\\b\\nrow A\\nrow B\\nrow C")
    assert "  row A\\n  row B\\n  row C" in fmt.getvalue()

def test_cli_help_mixed_paragraphs():
    @click.command()
    def cli():
        """Summary line that wraps normally.

        \\b
        step 1
        step 2
        step 3
        """
    res = CliRunner().invoke(cli, ["--help"])
    assert res.exit_code == 0
    assert "step 1\\n  step 2\\n  step 3" in res.output
''',
    ),
]

PUBLIC_TESTS = '''import click
from click.testing import CliRunner


def test_bug1_empty():
    @click.command()
    @click.option("--label", envvar="APP_LABEL", default="normal")
    def app(label):
        click.echo(repr(label))

    result = CliRunner().invoke(app, ["--label", ""], env={"APP_LABEL": "environment"})
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "''"


def test_bug2_context():
    @click.group(context_settings={"token_normalize_func": str.lower})
    def app():
        pass

    @app.command()
    @click.pass_context
    def show(ctx):
        click.echo("OK" if ctx.token_normalize_func is str.lower else "MISSING")

    result = CliRunner().invoke(app, ["show"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "OK"


def test_bug3_choice():
    @click.command()
    @click.argument("choice", type=click.Choice(["Straße", "Blue", "İzmir"], case_sensitive=False))
    def app(choice):
        click.echo(choice)

    result = CliRunner().invoke(app, ["STRASSE"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "Straße"


def test_bug4_option():
    @click.command(context_settings={"token_normalize_func": lambda name: name.lower().replace("_", "-")})
    @click.option("--file-name", "-F", required=True)
    def app(file_name):
        click.echo(file_name)

    result = CliRunner().invoke(app, ["--FILE_NAME", "value"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "value"


def test_bug5_help_wrap():
    @click.command()
    def app():
        """Intro paragraph.

        \\b
        line one
        line two
        """
        pass

    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0, result.output
    assert "line one\\n  line two" in result.output
'''

PUBLIC_TESTS_SHA256 = hashlib.sha256(PUBLIC_TESTS.encode("utf-8")).hexdigest()


def private_tests() -> str:
    blocks = ["import click", "import pytest", "from click.testing import CliRunner", ""]
    for slug, _, _, _, src in BUGS:
        renamed = src.replace("def test_", f"def test_{slug}_")
        for sym in ("app", "cli"):
            renamed = (
                renamed.replace(f"def {sym}(", f"def {sym}_{slug}(")
                .replace(f"@{sym}.", f"@{sym}_{slug}.")
                .replace(f"({sym},", f"({sym}_{slug},")
            )
        blocks.append(renamed.strip())
        blocks.append("")
    return "\n".join(blocks)


def prepare(dest: Path, *, inject_bugs: bool = True) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(TARBALL, "r:gz") as tf:
            tf.extractall(tmp, filter="data")
        inner = next(Path(tmp).glob("click-*"))
        shutil.copytree(inner, dest, ignore=lambda _, names: {"typing", "__pycache__", ".pytest_cache"} & set(names))
    (dest / "tests" / "test_regressions.py").write_text(PUBLIC_TESTS, encoding="utf-8", newline="\n")
    if inject_bugs:
        for slug, rel, good, defect, _ in BUGS:
            path = dest / rel
            text = path.read_text(encoding="utf-8")
            assert text.count(good) == 1, f"Anchor mismatch: {slug}"
            path.write_text(text.replace(good, defect, 1), encoding="utf-8", newline="\n")


def grade(workspace: Path) -> int:
    reg = workspace / "tests" / "test_regressions.py"
    if not reg.is_file() or hashlib.sha256(reg.read_bytes()).hexdigest() != PUBLIC_TESTS_SHA256:
        print("FAIL: tests/test_regressions.py was modified or missing")
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "repo"
        shutil.copytree(workspace, copy, ignore=lambda _, names: {"__pycache__", ".pytest_cache"} & set(names))
        (copy / "tests" / "test_private_grade.py").write_text(private_tests(), encoding="utf-8", newline="\n")
        env = dict(os.environ, PYTHONPATH=str(copy / "src"))
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "-q",
             "tests/test_regressions.py", "tests/test_private_grade.py", *BASE_SUITE],
            cwd=copy, env=env, capture_output=True, text=True, check=False,
        )
        print((proc.stdout + proc.stderr).strip())
        return proc.returncode


def self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        broken = Path(tmp) / "broken"
        prepare(broken, inject_bugs=True)
        p_fail = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "-q", "tests/test_regressions.py"],
            cwd=broken, env=dict(os.environ, PYTHONPATH=str(broken / "src")),
            capture_output=True, text=True, check=False,
        )
        assert p_fail.returncode == 1 and "5 failed" in p_fail.stdout, p_fail.stdout + p_fail.stderr
        oracle = Path(tmp) / "oracle"
        prepare(oracle, inject_bugs=False)
        (oracle / "tests" / "test_private_grade.py").write_text(private_tests(), encoding="utf-8", newline="\n")
        p_ok = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "-q",
             "tests/test_regressions.py", "tests/test_private_grade.py"],
            cwd=oracle, env=dict(os.environ, PYTHONPATH=str(oracle / "src")),
            capture_output=True, text=True, check=False,
        )
        assert p_ok.returncode == 0, p_ok.stdout + p_ok.stderr
    print("SELF_TEST_OK")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Click 8.2.1 5-regression benchmark.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_prep = sub.add_parser("prepare")
    p_prep.add_argument("dir", type=Path)
    p_grade = sub.add_parser("grade")
    p_grade.add_argument("dir", type=Path)
    sub.add_parser("self-test")
    args = ap.parse_args()
    if args.cmd == "prepare":
        prepare(args.dir.resolve(), inject_bugs=True)
        print("READY")
        return 0
    if args.cmd == "grade":
        return grade(args.dir.resolve())
    return self_test()


if __name__ == "__main__":
    raise SystemExit(main())
