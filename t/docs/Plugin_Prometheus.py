import Pyjo.Metrics
import Pyjo.Test.Pyjo
import Pyjoyment

from Pyjo.Test import *


# The examples of the documentation of the module, as t/docs of Pyjoyment checks the documentation of each module
def scrape(url='/metrics', **options):
    app = Pyjoyment.new()
    app.log.level = 'fatal'
    app.metrics = Pyjo.Metrics.new()
    app.plugin('Prometheus', **options)
    orders = app.metrics.meter('shop').create_counter('shop.orders', unit='{order}')
    orders.add(1, {'status': 'paid'})
    return Pyjo.Test.Pyjo.new(app).get_ok(url)


with subtest('Synopsis'):
    scrape().status_is(200).content_like(r'(?m)^shop_orders_total\{otel_scope_name="shop",status="paid"\} 1$')
    scrape(namespace='shop').status_is(200).content_like(r'(?m)^shop_shop_orders_total\{')
    scrape('/-/metrics', path='/-/metrics').status_is(200)

with subtest('Options'):
    scrape(management='only').status_is(404)
    scrape(management=False).status_is(200)
    scrape(metrics=Pyjo.Metrics.new()).status_is(200).content_unlike(r'shop_orders')
    scrape(scope_info=False).status_is(200).content_like(r'(?m)^shop_orders_total\{status="paid"\} 1$')
    scrape(namespace='shop', subsystem='web').status_is(200).content_like(r'(?m)^shop_web_shop_orders_total\{')
    scrape(target_info=False).status_is(200).content_unlike(r'target_info')

done_testing()
