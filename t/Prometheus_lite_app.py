import Pyjo.IOLoop
import Pyjo.Metrics
import Pyjo.Prometheus
import Pyjo.Server.Daemon
import Pyjo.Test.Pyjo
import Pyjo.UserAgent
import Pyjoyment

from Pyjo.Test import *

import os
import signal
import sys


# An application with metrics of its own, as the ones of the singleton are those of every application of the process
def application(**options):
    app = Pyjoyment.new()
    app.log.level = 'fatal'
    app.metrics = Pyjo.Metrics.new()
    prometheus = app.plugin('Prometheus', **options)
    app.routes.get('/hello/<name>').to(cb=lambda c: c.render(text='Hello!'))
    return app, prometheus


with subtest('Scrape'):
    app, prometheus = application()
    isa_ok(prometheus, Pyjo.Prometheus.object, 'the plugin returns the reader')
    ok(app.metrics.recording, 'the metrics record')
    t = Pyjo.Test.Pyjo.new(app)
    t.get_ok('/hello/joe').status_is(200)
    t.get_ok('/hello/ann').status_is(200)
    (
        t.get_ok('/metrics')
        .status_is(200)
        .header_is('Content-Type', 'text/plain; version=0.0.4; charset=utf-8')
        .content_like(r'(?m)^# TYPE http_server_request_duration_seconds histogram$')
        .content_like(r'(?m)^http_server_request_duration_seconds_count\{.*http_route="/hello/<name>".*\} 2$')
        .content_like(r'(?m)^http_server_request_duration_seconds_bucket\{.*,le="\+Inf"\} 2$')
        .content_like(r'(?m)^http_server_active_requests\{.*\} 1$')
        .content_like(r'(?m)^target_info\{')
        .content_like(r'otel_scope_name=')
    )
    t.head_ok('/metrics').status_is(200)
    t.post_ok('/metrics').status_is(404)

with subtest('Options'):
    app, prometheus = application(
        namespace='shop', path='/-/metrics', scope_info=False, subsystem='web', target_info=False
    )
    t = Pyjo.Test.Pyjo.new(app)
    t.get_ok('/hello/joe').status_is(200)
    (
        t.get_ok('/-/metrics')
        .status_is(200)
        .content_like(r'(?m)^shop_web_http_server_request_duration_seconds_count\{.*\} 1$')
        .content_unlike(r'target_info|otel_scope')
    )
    t.get_ok('/metrics').status_is(404)

with subtest('Metrics and route of its own'):
    metrics = Pyjo.Metrics.new()
    app = Pyjoyment.new()
    app.log.level = 'fatal'
    app.metrics = Pyjo.Metrics.new()

    def authorized(c):
        if c.param('token') == 'secret':
            return True
        c.render(text='denied', status=401)

    app.plugin('Prometheus', metrics=metrics, route=app.routes.under('/admin', authorized))
    ok(not app.metrics.recording, 'not the metrics of the application')
    metrics.meter('test').create_counter('hits').add(1)
    t = Pyjo.Test.Pyjo.new(app)
    t.get_ok('/admin/metrics').status_is(401).content_is('denied')
    t.get_ok('/admin/metrics?token=secret').status_is(200).content_like(r'(?m)^hits_total\{.*\} 1$')

with subtest('Port of management'):
    for management, expected in ((True, (404, 200)), ('only', (404, 200)), (False, (200, 404))):
        app, prometheus = application(management=management)
        listen = ['http://127.0.0.1', 'http://127.0.0.1?management=1']
        daemon = Pyjo.Server.Daemon.new(app=app, listen=listen, silent=True).start()
        ua = Pyjo.UserAgent.new(ioloop=Pyjo.IOLoop.singleton)
        got = []
        for port in daemon.ports():
            ua.get_p(f'http://127.0.0.1:{port}/metrics').then(lambda tx, got=got: got.append(tx.res.code)).wait()
        is_deeply_ok(tuple(got), expected, f'management={management!r}')
        daemon.stop()

    app, prometheus = application(management='only')
    Pyjo.Test.Pyjo.new(app).get_ok('/metrics').status_is(404)

with subtest('Workers'):
    if not hasattr(os, 'fork'):
        skip('no os.fork', 1)

    # As the test of Pyjo.Server.Prefork in Pyjoyment
    elif sys.platform == 'darwin' and getattr(sys, 'pypy_translation_info', {}).get('translation.jit'):
        skip('PyPy with its JIT on macOS: the child of a fork fails', 1)
    else:
        import Pyjo.Server.Prefork

        from Pyjo.File import tempdir

        app, prometheus = application()
        queue = app.metrics.meter('test').create_gauge('queue')
        app.routes.get('/hit').to(cb=lambda c: (queue.set(1), c.render(text='ok')))
        listen = ['http://127.0.0.1', 'http://127.0.0.1?management=1']
        prefork = Pyjo.Server.Prefork.new(
            app=app, heartbeat_interval=0.5, listen=listen, pid_file=tempdir().child('prefork.pid'), workers=2
        )
        got = {}

        @prefork.on('heartbeat')
        def heartbeat(prefork, pid):
            if 'text' in got or prefork.healthy < 3 or prefork.ready < 2:
                return
            application, management = prefork.ports()
            ua = Pyjo.UserAgent.new()
            try:
                if 'hits' not in got:
                    got['hits'] = [ua.get(f'http://127.0.0.1:{application}/hit').res.code for _ in range(5)]
                    return
                text = ua.get(f'http://127.0.0.1:{management}/metrics').res.text
                if 'http_route="/hit"' in text and _count(text) == 5:
                    got['text'] = text
                    os.kill(os.getpid(), signal.SIGTERM)
            finally:
                ua.ioloop.reset()

        def _count(text):
            lines = [s for s in text.split('\n') if s.startswith('http_server_request_duration_seconds_count{')]
            return sum(int(s.rsplit(' ', 1)[1]) for s in lines if 'http_route="/hit"' in s)

        prefork.run()
        is_deeply_ok(got['hits'], [200] * 5, 'requests of the workers of the application')
        is_ok(_count(got['text']), 5, 'their histogram, of the worker of management')
        like_ok(got['text'], r'(?m)^queue\{.*pyjo_server_worker="[01]".*\} 1$', 'a gauge with its worker')
        like_ok(got['text'], r'(?m)^pyjo_server_workers_ready\{.*\} 2$', 'the workers that are ready')

done_testing()
