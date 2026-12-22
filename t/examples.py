import Pyjo.Test.Pyjo

from Pyjo.File import curfile
from Pyjo.Test import *


# The example, which README.md and the documentation include, as an application of its script
with subtest('shop.py'):
    t = Pyjo.Test.Pyjo.new(curfile().dirname().sibling('examples', 'shop.py'))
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
    )

done_testing()
