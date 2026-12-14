FROM python:3.12-slim

# iproute2: ScanSnack reads the interface MAC with `ip route get` (the iX500 checks it)
# tzdata: TZ=Europe/Berlin for file names and logs
RUN apt-get update \
 && apt-get install -y --no-install-recommends iproute2 tzdata \
 && rm -rf /var/lib/apt/lists/*

# ScanSnack is kept in this repository (vendor/scansnack, see VERSION there), so the image can be built
# even if the upstream repository disappears. Update it with tools/update_scansnack.sh.
COPY vendor/scansnack /tmp/scansnack
RUN pip install --no-cache-dir /tmp/scansnack && rm -rf /tmp/scansnack

COPY scan2pdf.py /app/scan2pdf.py

ENV PYTHONUNBUFFERED=1 \
    XDG_CONFIG_HOME=/config \
    OUTPUT_DIR=/consume

VOLUME ["/config", "/consume"]
ENTRYPOINT ["python", "/app/scan2pdf.py"]
