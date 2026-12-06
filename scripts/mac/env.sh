# Source me: `source scripts/mac/env.sh`  (macOS / Apple Silicon dev env)
# - JAVA_HOME -> Homebrew openjdk@25 (override via AIBRAIN_JAVA_HOME)
# - If .local/certs/truststore.p12 exists (corporate TLS-intercepting proxy),
#   every JVM (Gradle daemon, Loom workers, launch_fabric.py) trusts it.
#   Build it with scripts/mac/make_truststore.sh.
_repo="$(cd "$(dirname "${BASH_SOURCE[0]:-${(%):-%x}}")/../.." && pwd)"
JAVA_HOME="${AIBRAIN_JAVA_HOME:-/opt/homebrew/opt/openjdk@25/libexec/openjdk.jdk/Contents/Home}"
export JAVA_HOME PATH="$JAVA_HOME/bin:$PATH"
if [ -f "$_repo/.local/certs/truststore.p12" ]; then
  export JAVA_TOOL_OPTIONS="-Djavax.net.ssl.trustStore=$_repo/.local/certs/truststore.p12 -Djavax.net.ssl.trustStorePassword=changeit -Djavax.net.ssl.trustStoreType=PKCS12"
fi
# The shell may run under Rosetta (arch=i386); run gradle natively:
gw() { (cd "${1:-$_repo}" && arch -arm64 ./gradlew "${@:2}"); }
