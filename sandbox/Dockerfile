FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 10001 sandbox

WORKDIR /sandbox
COPY runner.py /sandbox/runner.py
RUN chmod 555 /sandbox/runner.py

USER sandbox
ENTRYPOINT ["python3", "/sandbox/runner.py"]
