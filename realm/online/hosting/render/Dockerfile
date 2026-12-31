# syntax=docker/dockerfile:1

# For a host that makes images from Git but can't build the program, such as Render. Everything comes from a
# release of this repository, and each file is checked against its checksum.
FROM scratch
ARG RELEASE=https://github.com/Clar17y/PocketRealm-Rattle/releases/download/online-2026-12-31
# The mode also counts for the new folders above a file, so everything gets one that opens folders.
ADD --chmod=0555 --checksum=sha256:d6cf2a95932d769dc2159476c4c1cec628cad24716cf6187637b9c976796ba3a \
    $RELEASE/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
ADD --chmod=0555 --checksum=sha256:ba1eef085e83815c4ea9d079007aed65373f1a6f47e94829b0ae6f0f89c71437 \
    $RELEASE/notices.txt /NOTICES
ADD --chmod=0555 --checksum=sha256:c27a76a7b339b0c6276122aa65fcd5f2fb29823978cd9577e3ae1e9b61a02f9b \
    $RELEASE/online /online
USER 65532:65532
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD ["/online", "health"]
ENTRYPOINT ["/online"]
