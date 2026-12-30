# ---------------------------------------------------------------------------
# Stage 1: built-in models (YOLOX, Apache-2.0) converted to OpenVINO
# ---------------------------------------------------------------------------
FROM python:3.12-slim-bookworm AS models
# OPENVINO_TELEMETRY_OPTOUT: OpenVINO otherwise sends usage statistics to Google.
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONUNBUFFERED=1 OPENVINO_TELEMETRY_OPTOUT=1
RUN pip install "openvino>=2025.3,<2026"
WORKDIR /build
# Optional: put yolox_*.onnx in ./modeller to avoid downloading during the build.
COPY modeller/ /build/modeller/
COPY tools/prepare_models.py tools/model-checksums.json ./
ARG MODELS=yolox_tiny,yolox_s,yolox_m
RUN MODELS=${MODELS} python prepare_models.py /models 2>&1

# ---------------------------------------------------------------------------
# Stage 2: SynoArgus
# ---------------------------------------------------------------------------
FROM python:3.12-slim-bookworm
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONUNBUFFERED=1 \
    SYNOARGUS_DATA=/data SYNOARGUS_MODELS=/models OPENVINO_TELEMETRY_OPTOUT=1
# fonts-dejavu-core: labels on images. intel-opencl-icd: Intel iGPU support for OpenVINO.
RUN apt-get update && apt-get install -y --no-install-recommends \
      fonts-dejavu-core tzdata ocl-icd-libopencl1 intel-opencl-icd \
 && rm -rf /var/lib/apt/lists/*
# go2rtc (MIT, https://github.com/AlexxIT/go2rtc): live video for the Overview tab. No network port, only a socket file.
ARG GO2RTC_VERSION=1.9.9
# The build stops if the file does not match the checksum. Change both when changing version (empty: only printed).
ARG GO2RTC_SHA256=aca941066c816cd69f4d689bf556f924057f5087449c2fdd7d5854d9aaec8ea9
ADD https://github.com/AlexxIT/go2rtc/releases/download/v${GO2RTC_VERSION}/go2rtc_linux_amd64 /usr/local/bin/go2rtc
RUN sha256sum /usr/local/bin/go2rtc \
 && if [ -n "$GO2RTC_SHA256" ]; then echo "$GO2RTC_SHA256  /usr/local/bin/go2rtc" | sha256sum -c -; fi \
 && chmod 755 /usr/local/bin/go2rtc
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY --from=models /models /models
COPY app ./app
LABEL org.opencontainers.image.title="SynoArgus" \
      org.opencontainers.image.description="AI object detection alerts for Synology Surveillance Station" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.source="https://github.com/mostlyflawles/synoargus"
VOLUME ["/data"]
EXPOSE 8686
HEALTHCHECK --interval=60s --timeout=5s --start-period=60s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8686/api/state',timeout=4)" || exit 1
# No access log (the trigger token is part of the URL) and no blind trust in proxy headers (handled in the app).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8686", "--no-proxy-headers", "--no-access-log", "--no-server-header", "--timeout-graceful-shutdown", "5"]
