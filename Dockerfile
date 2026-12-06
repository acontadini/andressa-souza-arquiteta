# syntax=docker/dockerfile:1
ARG ERPNEXT_VERSION=v15.128.0
FROM frappe/erpnext:${ERPNEXT_VERSION}

USER root
COPY --chown=frappe:frappe app/andressa_studio /home/frappe/frappe-bench/apps/andressa_studio
USER frappe
WORKDIR /home/frappe/frappe-bench
RUN /home/frappe/frappe-bench/env/bin/pip install --no-cache-dir -e apps/andressa_studio \
 && (grep -qxF andressa_studio sites/apps.txt || printf '\nandressa_studio\n' >> sites/apps.txt) \
 && bench build --app andressa_studio --production \
 && cp -a /home/frappe/frappe-bench/assets /home/frappe/frappe-bench/assets-image
