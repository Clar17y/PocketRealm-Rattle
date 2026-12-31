# HOSTING.md has the commands. No base image: this folder holds the program, the licences and notices of
# what is compiled into it, and the CA bundle of the build machine.
FROM scratch
# Without --chmod, which would also close the new folders /etc and /etc/ssl for the user below.
COPY ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
COPY notices.txt /NOTICES
COPY --chmod=0555 online /online
USER 65532:65532
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD ["/online", "health"]
ENTRYPOINT ["/online"]
