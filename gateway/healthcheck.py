"""O gateway só está saudável quando a chave da aplicação já funciona."""

import os
import urllib.request

request = urllib.request.Request("http://127.0.0.1:4000/v1/models",
                                 headers={"Authorization": f"Bearer {os.environ['GATEWAY_API_KEY']}"})
urllib.request.urlopen(request, timeout=3)
