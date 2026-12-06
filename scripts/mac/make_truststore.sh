#!/usr/bin/env bash
# Build .local/certs/truststore.p12 = JDK cacerts + a corporate root CA from the
# macOS System keychain. Needed when a TLS-intercepting proxy re-signs HTTPS
# (symptom: Gradle says "Plugin ... was not found" although the POM exists).
# Usage: scripts/mac/make_truststore.sh "Exact CA Common Name"
set -euo pipefail
cn="${1:?CA common name, e.g. the issuer root shown by: openssl s_client -connect maven.fabricmc.net:443 -showcerts}"
repo="$(cd "$(dirname "$0")/../.." && pwd)"; out="$repo/.local/certs"; mkdir -p "$out"
jh="${JAVA_HOME:-/opt/homebrew/opt/openjdk@25/libexec/openjdk.jdk/Contents/Home}"
security find-certificate -c "$cn" -p /Library/Keychains/System.keychain > "$out/corp-root-ca.pem"
rm -f "$out/truststore.p12"
"$jh/bin/keytool" -importkeystore -srckeystore "$jh/lib/security/cacerts" -srcstorepass changeit \
  -destkeystore "$out/truststore.p12" -deststoretype PKCS12 -deststorepass changeit -noprompt >/dev/null 2>&1
"$jh/bin/keytool" -importcert -alias corp-root-ca -file "$out/corp-root-ca.pem" \
  -keystore "$out/truststore.p12" -storepass changeit -noprompt
echo "ok: $out/truststore.p12 (+ corp-root-ca.pem for containers)"
