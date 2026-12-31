#!/bin/sh
# Sobe o LiteLLM e, em paralelo, garante que as chaves virtuais existam.
python /gateway/create_keys.py &
exec docker/prod_entrypoint.sh --config /gateway/config.yaml --port 4000
