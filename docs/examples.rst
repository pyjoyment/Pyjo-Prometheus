Examples
========

An application with metrics of its own
--------------------------------------

``examples/shop.py`` is an application of :mod:`Pyjoyment.Lite` with a counter
of its orders, a histogram of the durations of their payments and a gauge of
its queue, next to the metrics of Pyjoyment, with the metrics on a port of
management. ::

    python examples/shop.py prefork -l http://*:8080 -l 'http://*:9090?management=1'

.. include:: ../examples/shop.py
   :code: python

.. code-block:: console

    $ curl -X POST -d '{"amount": 42}' http://127.0.0.1:8080/orders
    {"paid":true}
    $ curl http://127.0.0.1:9090/metrics
    ...
    # HELP shop_orders_total Orders.
    # TYPE shop_orders_total counter
    shop_orders_total{otel_scope_name="shop",status="paid"} 1
    ...


Prometheus
----------

Prometheus scrapes the port of management:

.. code-block:: yaml

    scrape_configs:
      - job_name: shop
        static_configs:
          - targets: ["shop.example.com:9090"]

and in Kubernetes with the operator, the port ``management`` of the Service of
the application:

.. code-block:: yaml

    apiVersion: monitoring.coreos.com/v1
    kind: ServiceMonitor
    metadata:
      name: shop
    spec:
      selector:
        matchLabels:
          app.kubernetes.io/name: shop
      endpoints:
        - port: management

The requests in a second by route, and the 95th percentile of their
durations: ::

    sum by (http_route) (rate(http_server_request_duration_seconds_count[5m]))

    histogram_quantile(0.95, sum by (le, http_route) (rate(http_server_request_duration_seconds_bucket[5m])))
