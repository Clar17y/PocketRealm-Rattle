# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183

# For a host that makes images from Git but can't build the program, such as Render. Everything comes from a
# release of this repository, whose page names the commit that the program was built from. The checksums only
# prove that these are the files of that release. Its certificate authorities come from the machine that built the
# program. For a new version publish a release with the three files from realm/online/hosting, then change the
# address and the checksums here.
FROM scratch
ARG RELEASE=https://github.com/Clar17y/PocketRealm-Rattle/releases/download/online-2027-01-01b
# The mode also counts for the new folders above a file, so everything gets one that opens folders.
ADD --chmod=0555 --checksum=sha256:d6cf2a95932d769dc2159476c4c1cec628cad24716cf6187637b9c976796ba3a \
    $RELEASE/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
ADD --chmod=0555 --checksum=sha256:ba1eef085e83815c4ea9d079007aed65373f1a6f47e94829b0ae6f0f89c71437 \
    $RELEASE/notices.txt /NOTICES
ADD --chmod=0555 --checksum=sha256:7f03579b517e48f815662aa769c0f427dd0a6a1513cb93804abd0643570adbfa \
    $RELEASE/online /online
USER 65532:65532
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD ["/online", "health"]
ENTRYPOINT ["/online"]
