import Pyjo.Collection
import Pyjo.Metrics
import Pyjo.Prometheus

from Pyjo.Metrics import Export
from Pyjo.Test import *

import math


# The metrics alone, without the resource and the meter, which have subtests of their own
def rendered(record, **options):
    metrics = Pyjo.Metrics.new()
    prometheus = Pyjo.Prometheus.new(**{'scope_info': False, 'target_info': False, **options})
    metrics.add_reader(prometheus)
    record(metrics.meter('test'), metrics)
    return prometheus.render()


with subtest('Counter'):

    def record(meter, metrics):
        orders = meter.create_counter('shop.orders', unit='{order}', description='Orders.')
        orders.add(1, {'status': 'paid'})
        orders.add(2, {'status': 'paid'})
        orders.add(0.5, {'status': 'declined'})

    text = (
        '# HELP shop_orders_total Orders.\n'
        '# TYPE shop_orders_total counter\n'
        'shop_orders_total{status="paid"} 3\n'
        'shop_orders_total{status="declined"} 0.5\n'
    )
    is_ok(rendered(record), text, 'counter')

with subtest('Up-down counter and gauge'):

    def record(meter, metrics):
        meter.create_up_down_counter('active').add(-2)
        meter.create_gauge('temperature', unit='Cel').set(21.5)
        meter.create_observable_gauge('queue', callbacks=[lambda options: [Pyjo.Metrics.Observation(4)]])

    text = (
        '# TYPE active gauge\nactive -2\n'
        '# TYPE temperature_celsius gauge\ntemperature_celsius 21.5\n'
        '# TYPE queue gauge\nqueue 4\n'
    )
    is_ok(rendered(record), text, 'gauges without a description')

with subtest('Histogram'):

    def record(meter, metrics):
        duration = meter.create_histogram('pay', unit='s', explicit_bucket_boundaries_advisory=[0.00001, 0.5, 1, 5])
        for value in (0.5, 0.7, 10):
            duration.record(value, {'step': 'pay', 'le': 'x'})

    text = (
        '# TYPE pay_seconds histogram\n'
        'pay_seconds_bucket{_le="x",step="pay",le="1e-05"} 0\n'
        'pay_seconds_bucket{_le="x",step="pay",le="0.5"} 1\n'
        'pay_seconds_bucket{_le="x",step="pay",le="1.0"} 2\n'
        'pay_seconds_bucket{_le="x",step="pay",le="5.0"} 2\n'
        'pay_seconds_bucket{_le="x",step="pay",le="+Inf"} 3\n'
        'pay_seconds_sum{_le="x",step="pay"} 11.2\n'
        'pay_seconds_count{_le="x",step="pay"} 3\n'
    )
    is_ok(rendered(record), text, 'cumulative buckets, and an attribute "le" apart from the bound')

with subtest('Names and units'):
    counter = Export.AggregationTemporality.CUMULATIVE
    points = Pyjo.Collection.new()
    kinds = {
        'counter': Export.Sum(points, counter, True),
        'gauge': Export.Gauge(points),
        'updown': Export.Sum(points, counter, False),
    }
    for kind, name, unit, expected in (
        ('gauge', 'http.server.duration', 's', 'http_server_duration_seconds'),
        ('gauge', 'http.server.duration.seconds', 's', 'http_server_duration_seconds'),
        ('gauge', 'milliseconds', 's', 'milliseconds_seconds'),
        ('gauge', 'a..b--c', '', 'a_b_c'),
        ('gauge', 'speed', 'm/s', 'speed_meters_per_second'),
        ('gauge', 'rate', '{request}/s', 'rate_per_second'),
        ('gauge', 'rate', '1/s', 'rate_per_second'),
        ('gauge', 'use', '1', 'use_ratio'),
        ('updown', 'use', '1', 'use'),
        ('gauge', 'use', '%', 'use_percent'),
        ('gauge', 'size', 'By', 'size_bytes'),
        ('gauge', 'size', 'furlong', 'size_furlong'),
        ('counter', 'io', 'By', 'io_bytes_total'),
        ('counter', 'io.total', 'By', 'io_bytes_total'),
        ('counter', 'io_bytes_total', 'By', 'io_bytes_total'),
        ('counter', 'hits', '1', 'hits_total'),
    ):
        got = Pyjo.Prometheus._name(Export.Metric(name, '', unit, kinds[kind]), [])
        is_ok(got, expected, f'{kind} {name} of the unit "{unit}"')

    def record(meter, metrics):
        meter.create_counter('hits').add(1)

    is_ok(rendered(record, namespace='my-shop', subsystem='web').split('\n')[1], 'my_shop_web_hits_total 1', 'prefixes')
    is_ok(rendered(record, namespace='9lives').split('\n')[1], '_9lives_hits_total 1', 'no digit first')

with subtest('Labels'):

    def record(meter, metrics):
        meter.create_gauge('g').set(
            1,
            {
                'http.route': '/a"b\\c\nd',
                '9': 'digit',
                'a.b': 'second',
                'a-b': 'first',
                'bool': True,
                'int': 5,
                'float': 1.5,
                'list': ['x', 'ż'],
            },
        )

    text = (
        'g{_9="digit",a_b="first;second",bool="true",float="1.5",http_route="/a\\"b\\\\c\\nd",int="5",'
        'list="[\\"x\\",\\"ż\\"]"} 1'
    )
    is_ok(rendered(record).split('\n')[1], text, 'names, values and the ones that are the same label')

    def record(meter, metrics):
        meter.create_gauge('g', description='A \\ and\na line "quoted".').set(1)

    is_ok(rendered(record).split('\n')[0], '# HELP g A \\\\ and\\na line "quoted".', 'description')

with subtest('Values'):
    for value, expected in (
        (math.nan, 'NaN'),
        (math.inf, '+Inf'),
        (-math.inf, '-Inf'),
        (1e-7, '1e-07'),
        (10**20, None),
    ):
        got = rendered(lambda meter, metrics, value=value: meter.create_gauge('g').set(value)).split('\n')[1]
        is_ok(got, f'g {expected or value}', f'value {value}')

with subtest('Bounds'):
    for bound, expected in (
        (0, '0.0'),
        (1, '1.0'),
        (0.0001, '0.0001'),
        (0.00001, '1e-05'),
        (2.5e-7, '2.5e-07'),
        (100000, '100000.0'),
        (1000000, '1e+06'),
        (123456789, '1.23456789e+08'),
        (-3, '-3.0'),
        (-2500000, '-2.5e+06'),
        (math.inf, '+Inf'),
    ):
        is_ok(Pyjo.Prometheus._bound(bound), expected, f'canonical number of {bound}')

with subtest('Resource and meter'):
    metrics = Pyjo.Metrics.new(resource={'service.name': 'shop', 'service.instance.id': 7})
    prometheus = Pyjo.Prometheus.new(namespace='x')
    is_ok(metrics.add_reader(prometheus), metrics, 'added')
    attributes = {'team': 'a', 'version': 'dropped'}
    metrics.meter('shop', '1.0', 'https://example.com/1', attributes).create_gauge('g').set(1, {'a': 'b'})
    lines = prometheus.render().split('\n')
    is_deeply_ok(lines[:2], ['# HELP target_info Target metadata', '# TYPE target_info gauge'], 'no prefix')
    like_ok(lines[2], r'^target_info\{service_instance_id="7",service_name="shop",telemetry_sdk_.*\} 1$', 'resource')
    text = (
        'x_g{a="b",otel_scope_name="shop",otel_scope_schema_url="https://example.com/1",otel_scope_team="a",'
        'otel_scope_version="1.0"} 1'
    )
    is_ok(lines[4], text, 'meter')
    prometheus.target_info = prometheus.scope_info = False
    is_ok(prometheus.render(), '# TYPE x_g gauge\nx_g{a="b"} 1\n', 'without them')
    prometheus.shutdown()
    ok(not metrics.recording, 'removed')

with subtest('The same name twice'):
    warnings = []

    def record(meter, metrics):
        metrics.log.unsubscribe('message').on('message', lambda log, level, *lines: warnings.append((level, *lines)))
        meter.create_gauge('a.b', description='First.').set(1, {'x': '1'})
        meter.create_gauge('c').set(1)
        other = metrics.meter('other')
        other.create_gauge('a_b', description='Second.').set(2, {'x': '2'})
        other.create_histogram('a-b').record(1)
        other.create_gauge('c').set(3)

    text = '# HELP a_b First.\n# TYPE a_b gauge\na_b{x="1"} 1\na_b{x="2"} 2\n# TYPE c gauge\nc 1\n'
    is_ok(rendered(record), text, 'one group of a name, without another type nor a series that is there')
    is_deeply_ok(
        warnings,
        [
            ('warn', 'Metric "a-b" is left out, as "a_b" is a gauge already'),
            ('warn', 'Series of metric "c" are left out, as "c" has them already'),
        ],
        'warnings',
    )

    warnings.clear()
    metrics = Pyjo.Metrics.new()
    prometheus = Pyjo.Prometheus.new(scope_info=False, target_info=False)
    metrics.add_reader(prometheus)
    record(metrics.meter('test'), metrics)
    prometheus.render()
    prometheus.render()
    is_ok(len(warnings), 2, 'once, not at each scrape')

with subtest('Without metrics'):
    throws_ok(lambda: Pyjo.Prometheus.new().render(), RuntimeError, 'not added')
    is_ok(rendered(lambda meter, metrics: None), '', 'nothing recorded')

done_testing()
