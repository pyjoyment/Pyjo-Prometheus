[![Home](https://img.shields.io/badge/%F0%9F%8F%A0-Pyjoyment-02a7a0)](https://pyjoyment.dev/)
[![GitHub](https://img.shields.io/github/stars/pyjoyment/Pyjo-Prometheus?style=flat&label=GitHub%20%E2%AD%90&logo=github)](https://github.com/pyjoyment/Pyjo-Prometheus)
[![Documentation](https://img.shields.io/badge/docs-Read_the_Docs-blue?logo=readthedocs&logoColor=white)](https://pyjoyment.readthedocs.io/projects/pyjo-prometheus/en/stable/)
[![License](https://img.shields.io/github/license/pyjoyment/Pyjo-Prometheus.svg)](https://github.com/pyjoyment/Pyjo-Prometheus/blob/main/LICENSE)
[![PyPI](https://img.shields.io/pypi/v/Pyjo-Prometheus?logo=pypi&logoColor=white)](https://pypi.org/project/Pyjo-Prometheus/)
[![Tests](https://github.com/pyjoyment/Pyjo-Prometheus/actions/workflows/tests.yaml/badge.svg?branch=main)](https://github.com/pyjoyment/Pyjo-Prometheus/actions/workflows/tests.yaml)
[![Trunk Check](https://github.com/pyjoyment/Pyjo-Prometheus/actions/workflows/trunk-check.yaml/badge.svg?branch=main)](https://github.com/pyjoyment/Pyjo-Prometheus/actions/workflows/trunk-check.yaml)

# Pyjo-Prometheus

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/pyjoyment/Pyjoyment/main/Pyjoyment/resources/public/pyjo/logo-white-4x.png">
    <img src="https://raw.githubusercontent.com/pyjoyment/Pyjoyment/main/Pyjoyment/resources/public/pyjo/logo-black-4x.png" alt="Pyjoyment" width="322">
  </picture>
</p>

[Prometheus](https://prometheus.io) for
[Pyjoyment](https://pyjoyment.dev/).

`Pyjoyment.Plugin.Prometheus` answers the scrapes of Prometheus with the
metrics of an application and of Pyjoyment itself: the durations of its
requests by route, the requests in progress, the requests of its user agent,
the delay of the event loop, the connections and the workers of its server, and,
when the application adds them, those of the process and of Python.
`Pyjo.Prometheus` renders them in the text format, also without an application.

## Installation

From [PyPI](https://pypi.org/project/Pyjo-Prometheus/), with
[Pyjoyment](https://pypi.org/project/Pyjoyment/), which it depends on:

```sh
pip install Pyjo-Prometheus
```

or, in a project managed with [uv](https://docs.astral.sh/uv/):

```sh
uv add Pyjo-Prometheus
```

The development version is installed from the Git repository:

```sh
pip install git+https://github.com/pyjoyment/Pyjo-Prometheus
```

## Usage

```python
# Pyjoyment.Lite
plugin('Prometheus')

# Pyjoyment
app.plugin('Prometheus')
```

The metrics are on `/metrics`, on the port of management of the server, when
it has one, or on the port of the application, for everyone who reaches it:

```sh
python myapp.py prefork -l http://*:8080 -l 'http://*:9090?management=1'
curl http://127.0.0.1:9090/metrics
```

A scrape has the metrics of all the workers of the server. The options of the
plugin are `path`, `route`, `management`, `metrics`, `namespace`, `subsystem`,
`scope_info` and `target_info`, and `OTEL_SERVICE_NAME` names the service in
`target_info`.

The metrics of the process and of Python, as the CPU time, the memory, the
garbage collector and the uptime, are added with one line:

```python
import Pyjo.Metrics.Runtime

Pyjo.Metrics.Runtime.new(app.metrics)
```

## Examples

`examples/shop.py` is an application of `Pyjoyment.Lite` with metrics of its
own:

```python
import Pyjo.Metrics
import Pyjo.Metrics.Runtime

from Pyjoyment.Lite import *


# The metrics of the application and of Pyjoyment, on /metrics
plugin('Prometheus')

# The metrics of the process and of Python, as its CPU time, its memory and its garbage collector
Pyjo.Metrics.Runtime.new(app.metrics)

# The instruments of the application, created once
meter = app.metrics.meter('shop')
orders = meter.create_counter('shop.orders', unit='{order}', description='Orders.')
payment = meter.create_histogram(
    'shop.payment.duration',
    unit='s',
    description='Duration of the payment of an order.',
    explicit_bucket_boundaries_advisory=[0.1, 0.5, 1, 5],
)
queue = []
meter.create_observable_gauge(
    'shop.queue.size',
    callbacks=[lambda options: [Pyjo.Metrics.Observation(len(queue))]],
    unit='{order}',
    description='Orders to send.',
)


def pay(order):
    # The payment of an order, as a request to a payment gateway
    return order.get('amount', 0) > 0


@post('/orders')
def order(c):
    data = c.req.json() or {}
    with payment.time():
        paid = pay(data)
    orders.add(1, {'status': 'paid' if paid else 'declined'})
    if paid:
        queue.append(data)
    c.render(json={'paid': paid}, status=201)


app.start()
```

```console
$ curl -X POST -d '{"amount": 42}' http://127.0.0.1:3000/orders
{"paid":true}
$ curl http://127.0.0.1:3000/metrics
...
# HELP shop_orders_total Orders.
# TYPE shop_orders_total counter
shop_orders_total{otel_scope_name="shop",status="paid"} 1
...
```

`examples/monitoring.py` runs a test script of `Pyjo.Test`,
`examples/scenario.py`, against the shop every minute, with its results as
metrics. Without a service, the formatter of `pyjo-prove` writes them to a file
for the `textfile` collector of node_exporter:

```sh
pyjo-prove --formatter Pyjo.Prometheus.Formatter=/var/lib/node_exporter/shop.prom examples/scenario.py
```

## Documentation

The API of the modules, the options and the examples, with the configuration
of Prometheus, are on
[Read the Docs](https://pyjoyment.readthedocs.io/projects/pyjo-prometheus/en/stable/).

## Status

An exporter of the metrics of Pyjoyment in a distribution of its own, as the
format of Prometheus and its conventions change on their own.
