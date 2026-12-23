# syntax=docker/dockerfile:1
FROM ghcr.io/frappe/crm@sha256:ea54d3cb111b5a78e40407d2ddd94ea6dbcbae41d16d8882f5adb79c4fdf6d5c

USER root
# Frappe uses ps to identify the flow server before stopping it.
RUN apt-get update \
    && apt-get install -y --no-install-recommends procps \
    && rm -rf /var/lib/apt/lists/* \
    && ps -p 1 -o args= >/dev/null

USER frappe
WORKDIR /home/frappe/frappe-bench

RUN --mount=type=bind,target=/mnt/rutv-source \
    env/bin/python /mnt/rutv-source/deploy/build_overlay.py /mnt/rutv-source \
    && ln -sT "$PWD/assets" sites/assets

# Keep the upstream file permissions without changing the shared sites volume at startup.
ENTRYPOINT ["/bin/bash", "-c", "umask 0002; exec \"$@\"", "--"]
CMD ["start.sh"]
