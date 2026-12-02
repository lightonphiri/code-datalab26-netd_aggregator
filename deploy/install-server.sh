#!/bin/bash
# One-off server setup for NETD v2 (Ubuntu 24.04 or 26.04 LTS; manual chapter 3). Run as root after the packages of
# manual 3.1 are installed and the code is in /opt/netd (3.2). Installs under /opt/netd as user "netd": a swap file,
# Solr 9 (127.0.0.1:8983), Ruby (ruby-build) and uv (Python is installed by deploy.sh through uv). Each step is skipped
# when already done, so it is safe to run again. "install-server.sh --check" checks the prerequisites only.
set -euo pipefail
RUBY_VERSION=${RUBY_VERSION:-3.3.6}
SOLR_VERSION=${SOLR_VERSION:-9.11.0}
N=/opt/netd

# 0. Prerequisites (manual 3.1 and 3.2): stop with the list of what is missing, before anything is installed
missing=()
[ "$(id -u)" = 0 ] || missing+=("run as root (sudo)")
id netd >/dev/null 2>&1 || missing+=("user netd (manual 3.2)")
[ -f $N/deploy/deploy.sh ] || missing+=("the code in $N (manual 3.2)")
for c in git curl make gcc sqlite3 apache2ctl tesseract pdftoppm; do command -v $c >/dev/null || missing+=("command $c"); done
for h in openssl/ssl.h yaml.h zlib.h ffi.h readline/readline.h sqlite3.h; do
  [ -n "$(find /usr/include -path "*/$h" -print -quit 2>/dev/null)" ] || missing+=("header $h"); done
if command -v java >/dev/null; then
  JV=$(java -version 2>&1 | sed -n 's/.*version "\([0-9]*\).*/\1/p' | head -1)
  [ "${JV:-0}" -ge 11 ] || missing+=("Java 11 or later for Solr 9 (found ${JV:-unknown})")
else missing+=("Java 11 or later for Solr 9 (openjdk-21-jre-headless)"); fi
if [ ${#missing[@]} -gt 0 ]; then
  echo "install-server: missing prerequisites (manual chapter 3.1, 3.2):" >&2; printf '  - %s\n' "${missing[@]}" >&2; exit 1
fi
[ "${1:-}" = --check ] && { echo "install-server: prerequisites present (nothing installed: --check)"; exit 0; }

# 1. 2 GB swap file (safety net on a 4 GB server)
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# 2. Solr (slim distribution), bound to localhost, 512 MB heap
# ($N/solr holds the project's Solr configset; the Solr software goes in $N/solr-dist)
if [ ! -x $N/solr-dist/bin/solr ]; then
  cd /tmp && [ -f solr-$SOLR_VERSION-slim.tgz ] || curl -fsSLO https://dlcdn.apache.org/solr/solr/$SOLR_VERSION/solr-$SOLR_VERSION-slim.tgz
  tar xzf solr-$SOLR_VERSION-slim.tgz -C $N && mv $N/solr-$SOLR_VERSION-slim $N/solr-dist
  mkdir -p $N/solr-home && cp $N/solr-dist/server/solr/solr.xml $N/solr-home/
  chown -R netd:netd $N/solr-dist $N/solr-home
fi

# 3. Ruby via ruby-build (compiled once; uses existing build libraries)
if [ ! -x $N/ruby/bin/ruby ]; then
  cd /tmp && rm -rf ruby-build && git clone -q --depth 1 https://github.com/rbenv/ruby-build.git
  MAKE_OPTS=-j2 ruby-build/bin/ruby-build $RUBY_VERSION $N/ruby
  chown -R netd:netd $N/ruby
fi

# 4. uv (Python 3.12 and the harvester's packages are installed by deploy.sh with it)
if [ ! -x $N/bin/uv ]; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=$N/bin UV_NO_MODIFY_PATH=1 sh >/dev/null
  chown -R netd:netd $N/bin
fi
echo "install-server: done"
