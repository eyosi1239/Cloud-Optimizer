# Build the Linux binary with "make image" before packaging it.
FROM scratch
COPY bin/workload /workload
USER 65532:65532
ENV WORKLOAD_ADDR=:8080
EXPOSE 8080
ENTRYPOINT ["/workload"]
