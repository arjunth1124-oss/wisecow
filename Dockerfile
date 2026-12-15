FROM ubuntu:24.04

# fortune-mod + cowsay : needed by wisecow.sh
# netcat-openbsd       : the "nc -lN" web server used by wisecow.sh
# socat                : terminates TLS in the second container of the pod
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      fortune-mod fortunes-min cowsay netcat-openbsd socat \
 && rm -rf /var/lib/apt/lists/*

# Debian/Ubuntu install fortune and cowsay here, which is not on PATH by default
ENV PATH="/usr/games:${PATH}"

COPY --chmod=755 wisecow.sh /usr/local/bin/wisecow.sh

# wisecow.sh creates a named pipe in its working directory,
# so that directory must be writable by the non-root user.
RUN useradd --uid 10001 --no-create-home wisecow \
 && mkdir /work && chown wisecow /work
WORKDIR /work
USER 10001

EXPOSE 4499
CMD ["wisecow.sh"]
