# Reproduction image for HeritageRec (REPRODUCE.md). Every Python package is pinned by uv.lock; the base images and
# uv are pinned by version. PyTorch is the CPU build: no number in the paper needs a GPU to be recomputed from the
# committed runs.
#
#   docker build -t heritagerec .
#   docker run --rm heritagerec                       # fast path: re-evaluates the test split and checks every number
#   docker run --rm -it heritagerec bash              # anything else in scripts/

# Lucene (through pyserini, for BM25) needs Java 21; the JDK is copied from the official Temurin image.
FROM eclipse-temurin:21.0.5_11-jdk AS java

FROM python:3.12.8-slim
COPY --from=java /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk \
    PATH=/opt/java/openjdk/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHON=python \
    OMP_NUM_THREADS=1
WORKDIR /app

# git: the evaluation reads the commit hash and refuses test runs unless the analysis plan is committed (it asks
# git). Debian's git is not pinned; it only reads history and changes no number.
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/* \
 && git config --global --add safe.directory /app

# Dependencies first, so the layer is reused while only the code changes. The CUDA builds of torch and its NVIDIA
# packages are left out of the export and the CPU build of the same torch version is installed instead.
RUN pip install --no-cache-dir uv==0.13.9
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-dev --no-hashes --no-emit-project --quiet | grep -v -E '^(torch|triton|nvidia-)' > requirements.txt \
 && uv export --frozen --no-dev --no-hashes --no-emit-project --quiet | sed -n -E 's/^torch==([^ ;]+).*/\1/p' | head -1 > torch_version.txt \
 && test -s torch_version.txt \
 && pip install --no-cache-dir "torch==$(cat torch_version.txt)" --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

COPY . .
CMD ["bash", "scripts/reproduce.sh", "--fast"]
