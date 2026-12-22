"""
Pyjo.Prometheus - Metrics in the text format of Prometheus
==========================================================
::

    from Pyjo.Prometheus import Prometheus

    prometheus = Prometheus()

    # Or import the module, as in Google Python Style Guide

    import Pyjo.Metrics
    import Pyjo.Prometheus

    metrics = Pyjo.Metrics.new()
    prometheus = Pyjo.Prometheus.new()
    metrics.add_reader(prometheus)

    orders = metrics.meter('shop').create_counter('shop.orders', unit='{order}', description='Orders.')
    orders.add(1, {'status': 'paid'})

    # # HELP shop_orders_total Orders.
    # # TYPE shop_orders_total counter
    # shop_orders_total{otel_scope_name="shop",status="paid"} 1
    print(prometheus.render())

:mod:`Pyjo.Prometheus` is a :class:`~Pyjo.Metrics.Export.MetricReader` of
:mod:`Pyjo.Metrics` that renders the metrics of an application and of
Pyjoyment in the `text format
<https://prometheus.io/docs/instrumenting/exposition_formats/>`_ of
Prometheus, version ``0.0.4``, which a scrape reads. In an application of
:mod:`Pyjoyment`, :mod:`Pyjoyment.Plugin.Prometheus` adds it with a route for
the scrape.

Names
-----

The names are those that the `compatibility of OpenTelemetry and Prometheus
<https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/>`_
gives, so that the dashboards made for other exporters of OpenTelemetry work:

- a character that a name of Prometheus does not have is an underscore, so
  ``http.route`` is the label ``http_route``;
- the unit is a suffix, as a word, unless the name ends with it, so
  ``http.server.request.duration`` in ``s`` is
  ``http_server_request_duration_seconds``, ``By`` is ``bytes`` and ``By/s``
  is ``bytes_per_second``. A unit in braces, as ``{order}``, is left out, and
  a gauge of the unit ``1`` is a ``ratio``;
- a counter ends with ``_total``;
- the meter is the labels ``otel_scope_name``, ``otel_scope_version``,
  ``otel_scope_schema_url`` and ``otel_scope_`` with the name of each
  attribute of it, which :attr:`~Pyjo_Prometheus.scope_info` turns off;
- the resource is the metric ``target_info``, whose labels are its attributes,
  as ``service_name``, which :attr:`~Pyjo_Prometheus.target_info` turns off.

A counter is a counter, an up-down counter and a gauge are gauges, and a
histogram is a histogram, with its buckets, ``_sum`` and ``_count``.

Two metrics of the same name have to be of the same type: the later one is
left out with a warning in the log of the metrics, as is a series that is
there already, as the same instrument of two meters without
:attr:`~Pyjo_Prometheus.scope_info`.

Workers
-------

A scrape reaches one of the workers of :mod:`Pyjo.Server.Prefork`, so
:attr:`~Pyjo.Metrics.Export.MetricReader.workers` is true by default, unlike in
a reader of :mod:`Pyjo.Metrics.Export`: whichever worker answers renders the
metrics of all of them, with the counters and the histograms summed, and with
the label ``pyjo_server_worker`` of a gauge.

See also
--------

:mod:`Pyjoyment.Plugin.Prometheus`, :mod:`Pyjo.Prometheus.Formatter`,
:mod:`Pyjo.Metrics`, https://pyjoyment.dev,
https://prometheus.io.

Classes
-------
"""

import Pyjo.Metrics.Export

import importlib.metadata
import json
import math
import re

from collections.abc import Iterable, Mapping
from decimal import Decimal
from typing import Any


__version__ = importlib.metadata.version('Pyjo-Prometheus')
"""The version of the distribution, of its metadata, which the workflow Automated version sets in pyproject.toml."""

CONTENT_TYPE = 'text/plain; version=0.0.4; charset=utf-8'
"""The content type of the text format, for the response of a scrape."""

# The words of the units of UCUM, of the compatibility of OpenTelemetry and Prometheus
_UNITS = {
    '%': 'percent',
    'A': 'amperes',
    'By': 'bytes',
    'Cel': 'celsius',
    'GBy': 'gigabytes',
    'GiBy': 'gibibytes',
    'Hz': 'hertz',
    'J': 'joules',
    'KiBy': 'kibibytes',
    'MBy': 'megabytes',
    'MiBy': 'mebibytes',
    'TBy': 'terabytes',
    'TiBy': 'tebibytes',
    'V': 'volts',
    'W': 'watts',
    'd': 'days',
    'g': 'grams',
    'h': 'hours',
    'kBy': 'kilobytes',
    'm': 'meters',
    'min': 'minutes',
    'ms': 'milliseconds',
    'ns': 'nanoseconds',
    's': 'seconds',
    'us': 'microseconds',
}

# The words of a unit after a slash, as otlptranslator of Prometheus has them, where "m" is a minute
_PER_UNITS = {'s': 'second', 'm': 'minute', 'h': 'hour', 'd': 'day', 'w': 'week', 'mo': 'month', 'y': 'year'}

_INVALID = re.compile(r'[^a-zA-Z0-9]+')
_INVALID_NAME = re.compile(r'[^a-zA-Z0-9:]+')
_BRACES = re.compile(r'\{[^}]*\}')

type _Labels = tuple[tuple[str, str], ...]


class Pyjo_Prometheus(Pyjo.Metrics.Export.MetricReader):
    """
    :mod:`Pyjo.Prometheus` inherits all methods from
    :class:`Pyjo.Metrics.Export.MetricReader` and implements the following new
    ones.
    """

    def __init__(
        self,
        *,
        namespace: str | None = None,
        scope_info: bool = True,
        subsystem: str | None = None,
        target_info: bool = True,
        workers: bool = True,
    ) -> None:
        """::

            prometheus = Pyjo.Prometheus.new()
            prometheus = Pyjo.Prometheus.new(namespace='shop', scope_info=False)

        Construct a new :mod:`Pyjo.Prometheus` object, which
        :meth:`Pyjo.Metrics.Pyjo_Metrics.add_reader` adds.
        """
        super().__init__(workers=workers)

        self.namespace = namespace
        """::

            namespace = prometheus.namespace
            prometheus.namespace = 'shop'

        A prefix of the names of the metrics, but ``target_info``, defaults to
        none.
        """

        self.scope_info = scope_info
        """::

            boolean = prometheus.scope_info
            prometheus.scope_info = False

        The labels ``otel_scope_`` of the meter on every series, defaults to a
        true value.
        """

        self.subsystem = subsystem
        """::

            subsystem = prometheus.subsystem
            prometheus.subsystem = 'web'

        A prefix of the names after :attr:`namespace`, defaults to none.
        """

        self.target_info = target_info
        """::

            boolean = prometheus.target_info
            prometheus.target_info = False

        The metric ``target_info`` of the resource, defaults to a true value.
        """

        self._warned: set[str] = set()

    def format(self, data: Pyjo.Metrics.Export.MetricsData) -> str:
        """::

            text = prometheus.format(data)

        Render metrics that have been collected already, as
        :class:`~Pyjo.Metrics.Export.MetricsData`, in the text format.
        """
        families: dict[str, _Family] = {}
        for resource_metrics in data.resource_metrics:
            # One target, as an exporter of a process has one resource
            if self.target_info and 'target_info' not in families and (target := resource_metrics.resource.attributes):
                family = families['target_info'] = _Family('gauge', 'Target metadata')
                family.add('target_info', _labels(target.items()), '1')
            for scope_metrics in resource_metrics.scope_metrics:
                scope = _scope(scope_metrics) if self.scope_info else []
                for metric in scope_metrics.metrics:
                    self._metric(families, metric, scope)
        return ''.join(family.format(name) for name, family in families.items())

    def render(self) -> str:
        """::

            text = prometheus.render()

        Collect the metrics, with :meth:`~Pyjo.Metrics.Export.MetricReader.collect`,
        and render them in the text format, for a response of the content type
        :data:`CONTENT_TYPE`.
        """
        return self.format(self.collect())

    def _metric(
        self, families: dict[str, '_Family'], metric: Pyjo.Metrics.Export.Metric, scope: list[tuple[str, Any]]
    ) -> None:
        data = metric.data
        if isinstance(data, Pyjo.Metrics.Export.Histogram):
            type = 'histogram'
        elif isinstance(data, Pyjo.Metrics.Export.Sum) and data.is_monotonic:
            type = 'counter'
        else:
            type = 'gauge'

        name = _name(metric, [self.namespace, self.subsystem])
        if (family := families.get(name)) is None:
            family = families[name] = _Family(type, metric.description)
        elif family.type != type:
            return self._warn(f'Metric "{metric.name}" is left out, as "{name}" is a {family.type} already')

        added = True
        if isinstance(data, Pyjo.Metrics.Export.Histogram):
            for point in data.data_points:
                # The label of a bucket is not one of an attribute
                labels = _labels([*point.attributes.items(), *scope], reserved='le')
                samples: list[tuple[str, _Labels, str]] = []
                count = 0
                for bound, n in zip((*point.explicit_bounds, math.inf), point.bucket_counts, strict=True):
                    count += n
                    samples.append((f'{name}_bucket', (*labels, ('le', _bound(bound))), str(count)))
                samples.append((f'{name}_sum', labels, _value(point.sum)))
                samples.append((f'{name}_count', labels, str(point.count)))
                added = all([family.add(*sample) for sample in samples]) and added
        else:
            for point in data.data_points:
                labels = _labels([*point.attributes.items(), *scope])
                added = family.add(name, labels, _value(point.value)) and added
        if not added:
            self._warn(f'Series of metric "{metric.name}" are left out, as "{name}" has them already')

    # Once for each message, as a scrape comes again and again
    def _warn(self, message: str) -> None:
        if message not in self._warned and (metrics := self.metrics) is not None:
            self._warned.add(message)
            metrics.log.warn(message)


# The samples of a name, which the format has in one group, after its description and type
class _Family:
    def __init__(self, type: str, description: str) -> None:
        self.type = type
        self.description = description
        self.samples: dict[tuple[str, _Labels], str] = {}

    def add(self, name: str, labels: _Labels, value: str) -> bool:
        if (key := (name, labels)) in self.samples:
            return False
        self.samples[key] = value
        return True

    def format(self, name: str) -> str:
        lines: list[str] = []
        if self.description:
            description = self.description.replace('\\', r'\\').replace('\n', r'\n')
            lines.append(f'# HELP {name} {description}\n')
        lines.append(f'# TYPE {name} {self.type}\n')
        for (sample, labels), value in self.samples.items():
            pairs = ','.join(f'{label}="{_escape(text)}"' for label, text in labels)
            lines.append(f'{sample}{{{pairs}}} {value}\n' if pairs else f'{sample} {value}\n')
        return ''.join(lines)


def _escape(value: str) -> str:
    return value.replace('\\', r'\\').replace('"', r'\"').replace('\n', r'\n')


def _name(metric: Pyjo.Metrics.Export.Metric, prefixes: Iterable[str | None]) -> str:
    data = metric.data
    name = _INVALID_NAME.sub('_', metric.name).strip('_')
    counter = isinstance(data, Pyjo.Metrics.Export.Sum) and data.is_monotonic
    if counter:
        name = name.removesuffix('_total')

    # The unit comes before the suffix of the type
    unit = 'ratio' if metric.unit == '1' and isinstance(data, Pyjo.Metrics.Export.Gauge) else _unit(metric.unit)
    if unit and name != unit and not name.endswith(f'_{unit}'):
        name = f'{name}_{unit}'
    if counter:
        name = f'{name}_total'

    name = '_'.join([*(_INVALID_NAME.sub('_', p).strip('_') for p in prefixes if p), name])
    return f'_{name}' if name[0].isdigit() else name


def _unit(unit: str) -> str:
    main, _, per = _BRACES.sub('', unit).partition('/')
    if main == '1':
        main = ''
    words = [_word(main, _UNITS)]
    if per:
        words.append(f'per_{_word(per, _PER_UNITS)}')
    return '_'.join(word for word in words if word)


def _word(unit: str, words: dict[str, str]) -> str:
    unit = unit.strip()
    return words.get(unit) or _INVALID.sub('_', unit).strip('_')


def _scope(scope_metrics: Pyjo.Metrics.Export.ScopeMetrics) -> list[tuple[str, Any]]:
    scope = scope_metrics.scope
    own = {
        'otel_scope_name': scope.name,
        'otel_scope_version': scope.version,
        'otel_scope_schema_url': scope.schema_url,
    }
    # An attribute that is a label of the scope itself is dropped
    attributes = [
        (key, value)
        for name, value in (scope.attributes or {}).items()
        if _label(key := f'otel_scope_{name}') not in own
    ]
    return [(key, value) for key, value in own.items() if value] + attributes


def _label(key: str) -> str:
    name = re.sub('__+', '_', re.sub(r'[^a-zA-Z0-9_]', '_', key))
    return f'_{name}' if not name or name[0].isdigit() else name


def _labels(attributes: Iterable[tuple[str, Any]], reserved: str | None = None) -> _Labels:
    labels: dict[str, str] = {}
    # The values of the attributes that are the same label are joined, in the order of their keys
    for key, value in sorted(attributes, key=lambda item: item[0]):
        if (label := _label(key)) == reserved:
            label = f'_{label}'
        labels[label] = f'{labels[label]};{_text(value)}' if label in labels else _text(value)
    return tuple(sorted(labels.items()))


# The value of an attribute that is not a string, as OpenTelemetry gives it to a protocol of strings
def _text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, float) and not math.isfinite(value):
        return 'NaN' if math.isnan(value) else 'Infinity' if value > 0 else '-Infinity'
    if isinstance(value, Mapping | bool | int | float):
        return json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    return json.dumps(list(value), ensure_ascii=False, separators=(',', ':'))


def _value(value: int | float) -> str:
    if isinstance(value, float) and not math.isfinite(value):
        return 'NaN' if math.isnan(value) else '+Inf' if value > 0 else '-Inf'
    return str(value)


# A bound as the canonical number of OpenMetrics, "1.0", "1e-05" or "1e+06", so that the series is the same as the one of
# another exporter
def _bound(bound: float) -> str:
    if not math.isfinite(bound):
        return _value(float(bound))
    number = Decimal(repr(float(bound)))
    if not number:
        return '0.0'
    if -4 <= (exponent := number.adjusted()) < 6:
        return repr(float(bound))
    digits = ''.join(map(str, number.as_tuple().digits)).rstrip('0')
    mantissa = f'{digits[0]}.{digits[1:]}' if len(digits) > 1 else digits
    return f'{"-" if number < 0 else ""}{mantissa}e{exponent:+03d}'


new = Pyjo_Prometheus.new
object = Pyjo_Prometheus
Prometheus = Pyjo_Prometheus
