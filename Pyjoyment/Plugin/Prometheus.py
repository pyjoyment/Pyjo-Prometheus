"""
Pyjoyment.Plugin.Prometheus - Prometheus metrics plugin
=======================================================
::

    # Pyjoyment
    app.plugin('Prometheus')
    app.plugin('Prometheus', namespace='shop')

    # Pyjoyment.Lite
    plugin('Prometheus')
    plugin('Prometheus', path='/-/metrics')

:mod:`Pyjoyment.Plugin.Prometheus` answers the scrapes of `Prometheus
<https://prometheus.io>`_ with the metrics of the application and of
Pyjoyment, ``app.metrics`` of :mod:`Pyjo.Metrics`, in the text format of
:mod:`Pyjo.Prometheus`, whose names and labels it describes. ::

    $ curl http://127.0.0.1:3000/metrics
    # HELP target_info Target metadata
    # TYPE target_info gauge
    target_info{service_name="shop",...} 1
    # HELP http_server_request_duration_seconds Duration of HTTP server requests.
    # TYPE http_server_request_duration_seconds histogram
    http_server_request_duration_seconds_bucket{http_request_method="GET",http_route="/",...,le="0.005"} 1
    ...

The metrics record from the moment that the plugin is loaded, and cost nothing
without it. The instruments of the application are those of
:meth:`Pyjo.Metrics.Pyjo_Metrics.meter`, and ``OTEL_SERVICE_NAME`` names the
service in ``target_info``. ::

    # shop_orders_total{otel_scope_name="shop",status="paid"} 1
    orders = app.metrics.meter('shop').create_counter('shop.orders', unit='{order}')
    orders.add(1, {'status': 'paid'})

The metrics of the process and of Python, as the ``process_`` and ``go_`` ones
of a program in Go, are those of :mod:`Pyjo.Metrics.Runtime`, which the
application adds. ::

    # process_cpu_time_seconds_total{cpu_mode="user",otel_scope_name="Pyjo.Metrics.Runtime"} 0.25
    Pyjo.Metrics.Runtime.new(app.metrics)

The scrape is apart from the traffic of the application on a port of
management of the server, which an Ingress does not route to, and which the
metrics answer on alone when the server has one. Without one, they answer on
the port of the application, for everyone who reaches it. ::

    $ python myapp.py prefork -l http://*:8080 -l 'http://*:9090?management=1'

The scrape of one worker of :mod:`Pyjo.Server.Prefork` has the metrics of all
of them, so the plugin is loaded before the server starts its workers, as in
``startup`` of the application or in a script of :mod:`Pyjoyment.Lite`.

Options
-------

:mod:`Pyjoyment.Plugin.Prometheus` supports the following options.

management
~~~~~~~~~~
::

    # Pyjoyment.Lite
    plugin('Prometheus', management='only')

The listen sockets that answer the scrape, with the value of the condition
``management`` of :mod:`Pyjoyment.Routes`: ``True``, the default, for the ones
of management, and every one of a server without them, ``'only'`` for the ones
of management alone, and ``False`` for the ones of the application.

metrics
~~~~~~~
::

    # Pyjoyment.Lite
    plugin('Prometheus', metrics=Pyjo.Metrics.new())

The :mod:`Pyjo.Metrics` to render, defaults to ``app.metrics``.

namespace
~~~~~~~~~
::

    # Pyjoyment.Lite
    plugin('Prometheus', namespace='shop')

A prefix of the names of the metrics, defaults to none, so that the dashboards
of the semantic conventions of OpenTelemetry find the ones of Pyjoyment.

path
~~~~
::

    # Pyjoyment.Lite
    plugin('Prometheus', path='/-/metrics')

The path of the scrape, defaults to ``/metrics``.

route
~~~~~
::

    # Pyjoyment.Lite
    plugin('Prometheus', route=app.routes.under('/admin', authorized))

The route to add ``path`` to, as one that authorizes the scrape, defaults to
the routes of the application.

scope_info
~~~~~~~~~~
::

    # Pyjoyment.Lite
    plugin('Prometheus', scope_info=False)

The labels ``otel_scope_`` of the meter, defaults to a true value.

subsystem
~~~~~~~~~
::

    # Pyjoyment.Lite
    plugin('Prometheus', namespace='shop', subsystem='web')

A prefix of the names after ``namespace``, defaults to none.

target_info
~~~~~~~~~~~
::

    # Pyjoyment.Lite
    plugin('Prometheus', target_info=False)

The metric ``target_info`` of the resource, defaults to a true value.

See also
--------

:mod:`Pyjo.Prometheus`, :mod:`Pyjo.Metrics`, :mod:`Pyjo.Metrics.Runtime`,
:mod:`Pyjoyment.Plugin.Health`, https://pyjoyment.dev.

Classes
-------
"""

import Pyjo.Metrics.Export
import Pyjoyment.Plugin

import importlib

from typing import TYPE_CHECKING, Any


if TYPE_CHECKING:
    import Pyjoyment
    import Pyjoyment.Controller


# Pyright takes the regular package Pyjo of Pyjoyment, which hides the module of the checkout
_prometheus: Any = importlib.import_module('Pyjo.Prometheus')


class Pyjoyment_Plugin_Prometheus(Pyjoyment.Plugin.object):
    """
    :mod:`Pyjoyment.Plugin.Prometheus` inherits all methods from
    :mod:`Pyjoyment.Plugin` and implements the following new ones.
    """

    def register(self, app: 'Pyjoyment.object', conf: dict[str, Any] | None = None) -> Pyjo.Metrics.Export.MetricReader:
        """::

            prometheus = plugin.register(Pyjoyment.new())
            prometheus = plugin.register(Pyjoyment.new(), {'namespace': 'shop'})

        Add the route of the scrape to :mod:`Pyjoyment` application and return
        its :mod:`Pyjo.Prometheus` reader.
        """
        conf = conf or {}
        options = {k: conf[k] for k in ('namespace', 'scope_info', 'subsystem', 'target_info') if k in conf}
        prometheus = _prometheus.new(**options)
        metrics = conf.get('metrics')
        (metrics if metrics is not None else app.metrics).add_reader(prometheus)

        def scrape(c: 'Pyjoyment.Controller.object') -> None:
            c.res.headers.content_type = _prometheus.CONTENT_TYPE
            c.render(data=prometheus.render().encode())

        route = conf.get('route')
        (
            (route if route is not None else app.routes)
            .get(conf.get('path', '/metrics'))
            .requires(management=conf.get('management', True))
            .to(cb=scrape)
        )
        return prometheus


new = Pyjoyment_Plugin_Prometheus.new
object = Pyjoyment_Plugin_Prometheus
Prometheus = Pyjoyment_Plugin_Prometheus
