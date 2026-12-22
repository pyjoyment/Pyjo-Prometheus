import Pyjo.Prove

from Pyjoyment.Lite import *

import os
import sys


# The results of the scenario, and the metrics of the service itself, on /metrics
plugin('Prometheus')

directory = os.path.dirname(os.path.abspath(__file__))


# The scenario, a test script, in a process of its own, for less time than there is between two runs
async def check(loop):
    result = await Pyjo.Prove.run_script_p(
        'scenario.py',
        [sys.executable],
        dict(os.environ),
        cwd=directory,
        ioloop=loop,
        capture_stderr=True,
        metrics=app.metrics,
        timeout=50,
    )
    if result.passed:
        app.log.info(f'{result.path} passed in {result.time:.3f}s')
    else:
        app.log.error(f'{result.path} failed', *result.errors, *result.stderr)


# At the start of the server, and every minute
@hook('before_server_start')
def start(server, app):
    server.ioloop.next_tick(check)
    server.ioloop.recurring(60, check)


app.start()
