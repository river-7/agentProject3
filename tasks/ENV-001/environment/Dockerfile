FROM envrepair-flaskr:healthy AS healthy
USER root

FROM healthy AS prepared
COPY inject_fault.sh /tmp/inject_fault.sh
RUN sh /tmp/inject_fault.sh && rm /tmp/inject_fault.sh

FROM scratch
COPY --from=prepared / /
ENV PATH=/opt/blog/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin PIP_NO_INDEX=1 PIP_FIND_LINKS=/wheels PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
CMD ["sleep", "infinity"]
