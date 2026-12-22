import Pyjo.Test.Pyjo
import Pyjo.UserAgent

from Pyjo.Test import *

import os


url = os.environ.get('SHOP_URL', 'http://127.0.0.1:3000')

# A user agent of its own, which verifies the certificate of a live service, where the one of a test does not
t = Pyjo.Test.Pyjo.new()
t.ua = Pyjo.UserAgent.new()

with subtest('order'):
    t.post_ok(f'{url}/orders', json={'amount': 42}).status_is(201).json_is('/paid', True)

with subtest('declined order'):
    t.post_ok(f'{url}/orders', json={'amount': 0}).status_is(201).json_is('/paid', False)

done_testing()
