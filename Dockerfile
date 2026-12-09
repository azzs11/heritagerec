# HeritageRec images (REPRODUCE.md, deploy/README.md). Every Python package is pinned by uv.lock; the base images
# and uv are pinned by version. PyTorch is the CPU build: no number in the paper needs a GPU to be recomputed from
# the committed runs, and the service never runs a model on a GPU.
#
# Two targets share the dependency layer:
#
#   docker build -t heritagerec .                     # reproduce (the default, last stage)
#   docker run --rm heritagerec                       # fast path: re-evaluates the test split and checks every number
#   docker run --rm -it heritagerec bash              # anything else in scripts/
#
#   docker build --target runtime --build-arg GIT_SHA=$(git rev-parse HEAD) -t heritagerec:runtime .
#   docker run --rm -p 8080:8080 heritagerec:runtime  # the API and the site on http://localhost:8080
#
# The runtime image holds code, the static site and the tracked data only. The corpus snapshot, passages and BM25
# indexes are private (.dockerignore keeps them out of this context): mount them at run time,
#   -v $PWD/data/corpus_v1/records.jsonl.gz:/app/data/corpus_v1/records.jsonl.gz:ro -v $PWD/data/indexes:/app/data/indexes:ro
# or add them in the private release image (deploy step), which is pushed only to a private registry.

# Lucene (through pyserini, for BM25) needs Java 21, copied from the official Temurin images: the JDK for the
# reproduction image, the smaller JRE for the service.
FROM eclipse-temurin:21.0.5_11-jdk AS java
FROM eclipse-temurin:21.0.5_11-jre AS jre

# ---------- dependencies, shared by both targets ----------
FROM python:3.12.8-slim AS deps
ENV PYTHONUNBUFFERED=1 \
    OMP_NUM_THREADS=1
WORKDIR /app
# Dependencies first, so the layer is reused while only the code changes. The CUDA builds of torch and its NVIDIA
# packages are left out of the export and the CPU build of the same torch version is installed instead.
RUN pip install --no-cache-dir uv==0.13.9
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-dev --no-hashes --no-emit-project --quiet | grep -v -E '^(torch|triton|nvidia-)' > requirements.txt \
 && uv export --frozen --no-dev --no-hashes --no-emit-project --quiet | sed -n -E 's/^torch==([^ ;]+).*/\1/p' | head -1 > torch_version.txt \
 && test -s torch_version.txt \
 && pip install --no-cache-dir "torch==$(cat torch_version.txt)" --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

# ---------- the static site (web/out), built once and copied into the runtime ----------
FROM node:22.12.0-slim AS site
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
# Served from the same origin as the API, so the site calls relative /api/ paths (web/lib/api.ts).
RUN npm run build

# ---------- result files the Ledger and Lab pages read: JSON only, as scripts/build_space.sh copies ----------
FROM python:3.12.8-slim AS results
COPY results /results
RUN find /results -type f ! -name '*.json' -delete && find /results -type d -empty -delete

# ---------- runtime: the FastAPI server and the site in one process ----------
FROM deps AS runtime
COPY --from=jre /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk \
    PATH=/opt/java/openjdk/bin:$PATH \
    TOKENIZERS_PARALLELISM=false
RUN useradd --create-home --uid 1000 app
# The files the server reads (scripts/build_space.sh lists the same set).
COPY server ./server
COPY src ./src
COPY LICENSE ./
COPY data/graph ./data/graph
COPY data/explorer ./data/explorer
COPY data/gazetteer ./data/gazetteer
COPY data/seeds/curated ./data/seeds/curated
COPY data/corpus_v1 ./data/corpus_v1
COPY --from=results /results ./results
COPY --from=site /web/out ./web/out
# Last, so a new commit reuses every layer above: the server reports it on every response.
ARG GIT_SHA=unknown
ENV GIT_SHA=$GIT_SHA
USER app
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=4)"
CMD ["python", "-m", "server", "--host", "0.0.0.0", "--port", "8080", "--site", "web/out"]

# ---------- reproduce: the default target, unchanged in what it runs (CI job "Reproduce") ----------
FROM deps AS reproduce
COPY --from=java /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk \
    PATH=/opt/java/openjdk/bin:$PATH \
    PYTHON=python
# git: the evaluation reads the commit hash and refuses test runs unless the analysis plan is committed (it asks
# git). Debian's git is not pinned; it only reads history and changes no number.
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/* \
 && git config --global --add safe.directory /app
COPY . .
CMD ["bash", "scripts/reproduce.sh", "--fast"]
