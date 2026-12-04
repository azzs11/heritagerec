# HeritageRec's live demo: the FastAPI server and the static site in one container (decision 0012 addendum).
# Built from the folder that scripts/build_space.sh assembles, not from the repository root.

# Lucene (through pyserini) needs Java 21; the JDK is copied from the official Temurin image.
FROM eclipse-temurin:21-jdk AS java

FROM python:3.12-slim
COPY --from=java /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk \
    PATH=/opt/java/openjdk/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    OMP_NUM_THREADS=1 \
    TOKENIZERS_PARALLELISM=false

# Hugging Face Spaces run the container as user 1000.
RUN useradd -m -u 1000 user
WORKDIR /home/user/app

# The locked dependencies, with PyTorch's CPU build (pyserini imports torch; the demo never runs a model).
COPY --chown=user requirements.txt torch_version.txt ./
RUN pip install --no-cache-dir "torch==$(cat torch_version.txt)" --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

COPY --chown=user . .
USER user
EXPOSE 7860
CMD ["python", "-m", "server", "--host", "0.0.0.0", "--port", "7860", "--site", "web/out"]
