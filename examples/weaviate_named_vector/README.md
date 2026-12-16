# Match query IDs before comparing Recall@1

This example uses two named vectors in a disposable Weaviate collection. The question roster is fixed before either vector is queried. The two local vectors are defined by hand, so there are no model downloads or API keys. The collection contains only current documents, so Weaviate returns zero hits for the archive query on both sides. That query still earns a score of zero. The `--omit-candidate` run skips that query on one side to show how a missing score can inflate a mean.

Use Docker and `uv`. The example creates and removes its own randomly named collection on a loopback-only local server.

```sh
docker run --rm -d --name eval-weaviate-coverage \
  -p 127.0.0.1:18080:8080 -p 127.0.0.1:15051:50051 \
  -e AUTHENTICATION_ANONYMOUS_ACCESS_ENABLED=true \
  -e PERSISTENCE_DATA_PATH=/var/lib/weaviate -e CLUSTER_HOSTNAME=local \
  cr.weaviate.io/semitechnologies/weaviate:1.41.3
```

Once `curl -fsS http://127.0.0.1:18080/v1/.well-known/ready` returns success, run both controls.

```sh
uv run --python 3.12 --script compare_recall.py --omit-candidate
uv run --python 3.12 --script compare_recall.py
docker stop eval-weaviate-coverage
```

The first command exits 1 and withholds the mean because the candidate scored only 1 of 2 planned questions. The second exits 0 after both sides score 2 of 2, and shows mean Recall@1 of 0.00 for the baseline and 0.50 for the candidate. These scores come from a two-question fixture designed to exercise coverage accounting.
