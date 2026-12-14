FROM python:3.12-slim

# iproute2: ScanSnack reads the interface MAC with `ip route get` (the iX500 checks it)
# git: pip installs ScanSnack straight from GitHub
# tzdata: TZ=Europe/Berlin for file names and logs
RUN apt-get update \
 && apt-get install -y --no-install-recommends iproute2 git tzdata \
 && rm -rf /var/lib/apt/lists/*

# Pinned release; bump deliberately after checking the changelog
ARG SCANSNACK_REF=v0.6.2
RUN pip install --no-cache-dir "git+https://github.com/elte0/scansnack.git@${SCANSNACK_REF}"

COPY scan2pdf.py /app/scan2pdf.py

ENV PYTHONUNBUFFERED=1 \
    XDG_CONFIG_HOME=/config \
    OUTPUT_DIR=/consume

VOLUME ["/config", "/consume"]
ENTRYPOINT ["python", "/app/scan2pdf.py"]
