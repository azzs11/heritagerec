#!/usr/bin/env bash
# Loads the knowledge graph into Neo4j 5 running in Docker, so it can be explored with Cypher in the browser without
# installing Neo4j (decision 0029). The study itself never reads from Neo4j; this is the same graph, for looking at.
#
# What it does: writes the export if it is missing (src/graph/neo4j_export.py), imports it into a Docker volume with
# neo4j-admin (an empty database each time), starts Neo4j with authentication off (it listens on this machine only),
# then creates the indexes in schema.cypher. Open http://localhost:7474, leave the password empty, click Connect and
# paste a query from examples.cypher.
#
# Usage:
#   bash scripts/neo4j_local.sh          # import and start
#   bash scripts/neo4j_local.sh stop     # stop and remove the container (the volume is kept)
set -euo pipefail
cd "$(dirname "$0")/.."

IMAGE=neo4j:5-community
NAME=heritagerec-neo4j
VOLUME=heritagerec-neo4j-data
EXPORT=data/graph/neo4j_v1

if [ "${1:-}" = stop ]; then
  docker rm -f "$NAME" >/dev/null 2>&1 && echo "stopped $NAME" || echo "$NAME was not running"
  exit 0
fi

command -v docker >/dev/null || { echo "Docker is needed: https://docs.docker.com/get-docker/"; exit 1; }
[ -f "$EXPORT/nodes.csv.gz" ] || uv run python -m src.graph.neo4j_export

docker rm -f "$NAME" >/dev/null 2>&1 || true
echo "== importing the graph into an empty database"
docker run --rm -v "$VOLUME":/data -v "$PWD/$EXPORT":/import:ro "$IMAGE" \
  neo4j-admin database import full neo4j --overwrite-destination \
  --nodes=/import/nodes.csv.gz \
  --relationships=/import/relationships_core.csv.gz \
  --relationships=/import/relationships_proximity.csv.gz \
  --array-delimiter=";" | tail -3

echo "== starting Neo4j"
# 127.0.0.1 only: with authentication off, nothing outside this machine may reach it.
docker run -d --name "$NAME" -p 127.0.0.1:7474:7474 -p 127.0.0.1:7687:7687 \
  -e NEO4J_AUTH=none -v "$VOLUME":/data -v "$PWD/$EXPORT":/import:ro "$IMAGE" >/dev/null
for _ in $(seq 1 60); do
  docker exec "$NAME" cypher-shell "RETURN 1" >/dev/null 2>&1 && break
  sleep 2
done
docker exec "$NAME" cypher-shell -f /import/schema.cypher
# Neo4j Browser captions a node by its `name`; the export keeps names as label_en, label_hi and label_kn. This copies
# one into `name` in this local database only, for display; the export files are not changed.
docker exec "$NAME" cypher-shell \
  "MATCH (n) SET n.name = coalesce(n.label_en, n.label_hi, n.label_kn, n.id)" >/dev/null
docker exec "$NAME" cypher-shell --format plain \
  "MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS relationships"
echo "== ready: open http://localhost:7474, leave the password empty and click Connect (authentication is off),"
echo "   then try a query from $EXPORT/examples.cypher"
echo "   stop it with: bash scripts/neo4j_local.sh stop"
