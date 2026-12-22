import Pyjo.Metrics

from Pyjo.Test import *


# The examples of the documentation of the module, as t/docs of Pyjoyment checks the documentation of each module
with subtest('Synopsis'):
    from Pyjo.Prometheus import Prometheus

    prometheus = Prometheus()
    isa_ok(prometheus, Pyjo.Metrics.Export.MetricReader, 'class')

    # Or import the module, as in Google Python Style Guide

    import Pyjo.Prometheus

    metrics = Pyjo.Metrics.new()
    prometheus = Pyjo.Prometheus.new()
    metrics.add_reader(prometheus)

    orders = metrics.meter('shop').create_counter('shop.orders', unit='{order}', description='Orders.')
    orders.add(1, {'status': 'paid'})

    text = (
        '# HELP shop_orders_total Orders.\n'
        '# TYPE shop_orders_total counter\n'
        'shop_orders_total{otel_scope_name="shop",status="paid"} 1\n'
    )
    ok(prometheus.render().endswith(text), 'text format')

with subtest('new and attributes'):
    prometheus = Pyjo.Prometheus.new(namespace='shop', scope_info=False)
    is_ok(prometheus.namespace, 'shop', 'namespace')
    is_ok(prometheus.scope_info, False, 'scope_info')
    is_ok(prometheus.subsystem, None, 'subsystem')
    is_ok(prometheus.target_info, True, 'target_info')
    is_ok(prometheus.workers, True, 'the metrics of all the workers')

with subtest('format and CONTENT_TYPE'):
    metrics = Pyjo.Metrics.new()
    prometheus = Pyjo.Prometheus.new(target_info=False)
    metrics.add_reader(prometheus)
    metrics.meter('shop').create_gauge('g').set(1)
    is_ok(prometheus.format(prometheus.collect()), prometheus.render(), 'collected already')
    is_ok(Pyjo.Prometheus.CONTENT_TYPE, 'text/plain; version=0.0.4; charset=utf-8', 'content type')

done_testing()
