import Pyjo.Metrics
import Pyjo.Prometheus

from Pyjo.Test import *

import math


# The parser of the official client of Prometheus reads what Pyjo.Prometheus writes, with its values
try:
    from prometheus_client.parser import text_string_to_metric_families
except ImportError:
    plan(skip_all='prometheus-client of the group test is required for this test')

metrics = Pyjo.Metrics.new(resource={'service.name': 'shop "1"\n'})
prometheus = Pyjo.Prometheus.new()
metrics.add_reader(prometheus)
meter = metrics.meter('shop', '1.0')
meter.create_counter('shop.orders', unit='{order}', description='Orders \\ of\nthe shop.').add(
    3, {'status': 'p"a\\i\nd'}
)
meter.create_gauge('nan').set(math.nan)
duration = meter.create_histogram('pay', unit='s', explicit_bucket_boundaries_advisory=[0.5, 1000000])
for value in (0.1, 7, 5000000):
    duration.record(value)

families = {family.name: family for family in text_string_to_metric_families(prometheus.render())}

with subtest('Counter'):
    family = families['shop_orders']
    is_ok(family.type, 'counter', 'type')
    is_ok(family.documentation, 'Orders \\ of\nthe shop.', 'description')
    labels = {'otel_scope_name': 'shop', 'otel_scope_version': '1.0', 'status': 'p"a\\i\nd'}
    is_deeply_ok(family.samples[0].labels, labels, 'labels')
    is_ok(family.samples[0].value, 3, 'value')

with subtest('Gauge'):
    ok(math.isnan(families['nan'].samples[0].value), 'NaN')
    is_ok(families['target_info'].samples[0].labels['service_name'], 'shop "1"\n', 'resource')

with subtest('Histogram'):
    family = families['pay_seconds']
    is_ok(family.type, 'histogram', 'type')
    got = [(s.name, s.labels.get('le'), s.value) for s in family.samples]
    expected = [
        ('pay_seconds_bucket', '0.5', 1),
        ('pay_seconds_bucket', '1e+06', 2),
        ('pay_seconds_bucket', '+Inf', 3),
        ('pay_seconds_sum', None, 5000007.1),
        ('pay_seconds_count', None, 3),
    ]
    is_deeply_ok(got, expected, 'buckets')

done_testing()
