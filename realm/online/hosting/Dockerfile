# HOSTING.md has the command. The build context is this folder, `realm` is a second one with the sources.
FROM python:3.12-slim AS checked
COPY --from=realm checks/foreign.py /realm/checks/foreign.py
COPY --from=realm foreign/openrattle /realm/foreign/openrattle
RUN --network=none python3 -B realm/checks/foreign.py realm/foreign/openrattle

FROM gcr.io/distroless/static-debian12:nonroot AS roots
FROM scratch
COPY --from=roots /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
COPY --from=checked /realm/foreign/openrattle/LICENSE /LICENSE
COPY --from=checked /realm/foreign/openrattle/NOTICE /NOTICE
COPY --chmod=0555 online /online
USER 65532:65532
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD ["/online", "health"]
ENTRYPOINT ["/online"]
