import Pyjo.Promise
import Pyjo.Server.Daemon
import Pyjo.Test.Pyjo

from Pyjo.File import curfile
from Pyjo.Test import *

import os

from unittest import mock


examples = curfile().dirname().sibling('examples')

# The examples, which README.md and the documentation include, as applications of their scripts
with subtest('shop.py'):
    t = Pyjo.Test.Pyjo.new(examples.child('shop.py'))
    t.post_ok('/orders', json={'amount': 42}).status_is(201).json_is('/paid', True)
    t.post_ok('/orders', json={'amount': 0}).status_is(201).json_is('/paid', False)
    (
        t.get_ok('/metrics')
        .status_is(200)
        .content_like(r'(?m)^shop_orders_total\{otel_scope_name="shop",status="paid"\} 1$')
        .content_like(r'(?m)^shop_orders_total\{otel_scope_name="shop",status="declined"\} 1$')
        .content_like(r'(?m)^shop_payment_duration_seconds_bucket\{otel_scope_name="shop",le="0\.1"\} 2$')
        .content_like(r'(?m)^shop_queue_size\{otel_scope_name="shop"\} 1$')
        .content_like(r'(?m)^http_server_request_duration_seconds_count\{.*http_route="/orders".*\} 2$')
        .content_like(r'(?m)^process_cpu_time_seconds_total\{cpu_mode="user",.*\} [\d.e-]+$')
        .content_like(r'(?m)^process_uptime_seconds\{.*\} [\d.e-]+$')
        .content_like(r'(?m)^python_info\{.*\} 1$')
    )

# The service with its scenario against the shop, both in the event loop of the test, which the process of the scenario
# does not block
with subtest('monitoring.py'):
    shop = Pyjo.Test.Pyjo.new(examples.child('shop.py')).app
    shop.log.level = 'fatal'
    daemon = Pyjo.Server.Daemon.new(app=shop, listen=['http://127.0.0.1'], silent=True).start()
    with mock.patch.dict(os.environ, {'SHOP_URL': f'http://127.0.0.1:{daemon.ports()[0]}'}):
        os.environ.pop('PYTHONPATH', None)
        t = Pyjo.Test.Pyjo.new(examples.child('monitoring.py'))
        t.app.log.level = 'fatal'
        t.app.server(Pyjo.Server.Daemon.new(app=t.app))
        for _ in range(100):
            if 'pyjo_prove_script_success{' in t.get_ok('/metrics').tx.res.text:
                break
            Pyjo.Promise.timer(0.1).wait()
    daemon.stop()
    (
        t.content_like(r'(?m)^pyjo_prove_script_success\{.*script="scenario\.py"\} 1$')
        .content_like(r'(?m)^pyjo_prove_test_success\{.*test="order"\} 1$')
        .content_like(r'(?m)^pyjo_prove_test_duration_seconds\{.*test="declined order"\} [\d.e-]+$')
    )

done_testing()
