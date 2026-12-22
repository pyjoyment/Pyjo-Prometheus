"""
Pyjo.Prometheus.Formatter - Results of tests for Prometheus
===========================================================
::

    $ pyjo-prove -l --formatter Pyjo.Prometheus.Formatter=/var/lib/node_exporter/shop.prom t/shop.py

:mod:`Pyjo.Prometheus.Formatter` is a formatter of :mod:`Pyjo.Prove`, for its
option ``--formatter``, that writes the results of the test scripts in the text
format of Prometheus: the metrics of the last run of each script and of its
test points, which the section Metrics of :mod:`Pyjo.Prove` lists. ::

    # HELP pyjo_prove_script_success Whether the last run of the test script passed.
    # TYPE pyjo_prove_script_success gauge
    pyjo_prove_script_success{script="t/shop.py"} 1
    ...
    # HELP pyjo_prove_test_duration_seconds Duration of the test point in the last run.
    # TYPE pyjo_prove_test_duration_seconds gauge
    pyjo_prove_test_duration_seconds{script="t/shop.py",test="order"} 0.412

The file is for the ``textfile`` collector of node_exporter, which reads the
files ``*.prom`` of a directory, so that a test script that ``cron``, a timer
of systemd or a CronJob of Kubernetes runs is a check of monitoring, without a
service of its own. :mod:`Pyjo.Prove` replaces the file at once, so that the
collector does not read a half of it. An application that runs the test script
itself gives the same metrics with :mod:`Pyjoyment.Plugin.Prometheus`.

The collector puts the files of the directory together, so they have neither
``target_info`` nor the labels ``otel_scope_``, and a script goes into one of
them only, as its series in two of them would be the same.

See also
--------

:mod:`Pyjo.Prometheus`, :mod:`Pyjo.Prove`, https://pyjoyment.dev,
https://github.com/prometheus/node_exporter#textfile-collector.

Functions
---------
"""

import Pyjo.Metrics
import Pyjo.Prove

from . import object as Prometheus

from collections.abc import Sequence


def format(results: Sequence[Pyjo.Prove.Result], elapsed: float) -> str:
    """::

        text = format(results, elapsed)

    The metrics of the results of :func:`Pyjo.Prove.run` in the text format of
    Prometheus, as :mod:`Pyjo.Prove` calls it with the seconds of the run.
    """
    prometheus = Prometheus.new(scope_info=False, target_info=False)
    metrics = Pyjo.Metrics.new().add_reader(prometheus)
    Pyjo.Prove.record(results, metrics)
    return prometheus.render()
