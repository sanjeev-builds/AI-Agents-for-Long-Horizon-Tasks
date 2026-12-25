# Optional for a separately approved installation. The original run used cached layers.
FROM python:3.11.15-slim-trixie
RUN python -m pip install --no-cache-dir pytest==9.1.1 pluggy==1.6.0 packaging==26.3 pygments==2.21.0 iniconfig==2.3.0
USER 65534:65534
WORKDIR /work
