import Pyjo.Prometheus.Formatter
import Pyjo.Prove

from Pyjo.File import tempdir
from Pyjo.Test import *

import os
import re
import subprocess
import sys


def tap(path, *lines):
    result = Pyjo.Prove.Result(path)
    for line in lines:
        Pyjo.Prove.parse(result, line)
    Pyjo.Prove.finish(result)
    return result


with subtest('format'):
    results = [
        tap('t/shop.py', 'ok 1 - order', 'not ok 2 - say "no"', 'ok 3 - later # skip not now', '1..3'),
        tap('t/die.py', 'ok 1 - order'),
    ]
    text = Pyjo.Prometheus.Formatter.format(results, 1.5)
    lines = text.split('\n')
    in_ok(lines, 'pyjo_prove_script_success{script="t/shop.py"} 0', 'script that failed')
    in_ok(lines, 'pyjo_prove_script_error{script="t/shop.py"} 0', 'with its tests only')
    in_ok(lines, 'pyjo_prove_script_error{script="t/die.py"} 1', 'script that died')
    in_ok(lines, 'pyjo_prove_test_success{script="t/shop.py",test="order"} 1', 'test point')
    in_ok(lines, 'pyjo_prove_test_success{script="t/shop.py",test="say \\"no\\""} 0', 'test point that failed')
    unlike_ok(text, r'pyjo_prove_test_success\{.*test="later"', 'no success of one that was skipped')
    in_ok(lines, 'pyjo_prove_test_skipped{script="t/shop.py",test="later"} 1', 'which is skipped')
    like_ok(text, r'(?m)^pyjo_prove_script_last_run_timestamp_seconds\{script="t/shop\.py"\} \d{10}\.\d+$', 'time')
    unlike_ok(text, r'target_info|otel_scope_', 'nothing that the files of a directory would have twice')
    is_ok(Pyjo.Prometheus.Formatter.format([], 0.0), '', 'no results')

with subtest('pyjo-prove'):
    dir = tempdir()
    dir.child('t').make_path()
    dir.child('t', 'shop.py').spew("from Pyjo.Test import *\n\nok(True, 'order')\ndone_testing()\n")
    # Not the options of a harness that runs this test, nor its relative path of the modules
    env = {k: v for k, v in os.environ.items() if k not in ('PYJO_PROVE_OPTS', 'PYTHONPATH')}
    p = subprocess.run(
        [sys.executable, '-m', 'Pyjo.Prove', '--formatter', 'Pyjo.Prometheus.Formatter=shop.prom', 't/shop.py'],
        cwd=dir.to_str(),
        env=env,
        capture_output=True,
        text=True,
    )
    is_ok(p.returncode, 0, 'right exit status') or diag(p.stderr)
    like_ok(p.stdout, r'(?m)^Result: PASS$', 'usual output')
    text = dir.child('shop.prom').slurp().decode()
    like_ok(text, r'(?m)^pyjo_prove_script_success\{script="t/shop\.py"\} 1$', 'file')
    names = [name for name in os.listdir(dir.to_str()) if re.search(r'\.prom', name)]
    is_deeply_ok(names, ['shop.prom'], 'nothing else for the collector')

done_testing()
