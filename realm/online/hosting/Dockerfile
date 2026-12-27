FROM gcr.io/distroless/static-debian12:nonroot AS roots
FROM scratch
COPY --from=roots /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
COPY --chmod=0555 online /online
USER 65532:65532
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD ["/online", "health"]
ENTRYPOINT ["/online"]
