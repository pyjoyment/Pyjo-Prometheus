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


A test as a service
-------------------

``examples/scenario.py`` is a test script of :mod:`Pyjo.Test` with a subtest
for each step, which checks the shop above, as ``pyjo-prove`` runs it in CI too:

.. include:: ../examples/scenario.py
   :code: python

``examples/monitoring.py`` runs it every minute, with its results as metrics,
as :mod:`Pyjo.Prove` lists them. ::

    SHOP_URL=https://shop.example.com python examples/monitoring.py daemon -l http://*:9090

.. include:: ../examples/monitoring.py
   :code: python

.. code-block:: console

    $ curl http://127.0.0.1:9090/metrics
    ...
    pyjo_prove_test_success{otel_scope_name="Pyjo.Prove",script="scenario.py",test="order"} 1
    ...


node_exporter
-------------

Without a service, ``cron`` runs the scenario, and the ``textfile`` collector of
node_exporter reads the file of :mod:`Pyjo.Prometheus.Formatter` from the
directory of its option ``--collector.textfile.directory``: ::

    * * * * * pyjo-prove --formatter Pyjo.Prometheus.Formatter=/var/lib/node_exporter/shop.prom scenario.py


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

An alert for a scenario that fails, and for one that is not run anymore, as a
gauge keeps its last value:

.. code-block:: yaml

    - alert: ShopScenarioFails
      expr: pyjo_prove_script_success{script="scenario.py"} == 0
      for: 3m
    - alert: ShopScenarioDoesNotRun
      expr: time() - pyjo_prove_script_last_run_timestamp_seconds{script="scenario.py"} > 300
