# HOSTING.md has the commands. No base image: this folder holds the program and the CA bundle of the
# build machine, the second context `realm` the licence and notice of the third-party code.
FROM scratch
# Without --chmod, which would also close the new folders /etc and /etc/ssl for the user below.
COPY ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
COPY --from=realm foreign/openrattle/LICENSE foreign/openrattle/NOTICE /
COPY --chmod=0555 online /online
USER 65532:65532
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD ["/online", "health"]
ENTRYPOINT ["/online"]
