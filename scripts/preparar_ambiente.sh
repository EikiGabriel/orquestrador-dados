#!/usr/bin/env bash
# Deixa o ambiente igual para todas as versões: Terraform, provider google (mirror local) e checkov.
# Idempotente: pode rodar quantas vezes quiser. Rode uma vez por container novo.
set -euo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$RAIZ/config.env"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
ARCH=linux_amd64

baixar_conferido() {  # baixar_conferido <url-base> <arquivo> <arquivo-sums> <destino>
  curl -fsS --max-time 300 -o "$TMP/$2" "$1/$2"
  curl -fsS --max-time 60 -o "$TMP/sums" "$1/$3"
  (cd "$TMP" && grep " $2\$" sums | sha256sum -c -) || { echo "checksum NÃO confere: $2" >&2; exit 1; }
  mv "$TMP/$2" "$4"
}

if terraform version 2>/dev/null | head -1 | grep -q "v$TERRAFORM_VERSAO"; then
  echo "terraform $TERRAFORM_VERSAO: ok"
else
  U="https://releases.hashicorp.com/terraform/$TERRAFORM_VERSAO"
  baixar_conferido "$U" "terraform_${TERRAFORM_VERSAO}_${ARCH}.zip" "terraform_${TERRAFORM_VERSAO}_SHA256SUMS" "$TMP/tf.zip"
  unzip -o -q "$TMP/tf.zip" -d "$TMP/tf" && install -m 755 "$TMP/tf/terraform" /usr/local/bin/terraform
  echo "terraform instalado: $(terraform version | head -1)"
fi

V="$PROVIDER_GOOGLE_VERSAO"
D="$HOME/.terraform.d/plugins/registry.terraform.io/hashicorp/google/$V/$ARCH"
if ls "$D"/terraform-provider-google_v"$V"* >/dev/null 2>&1; then
  echo "provider google $V (mirror local): ok"
else
  U="https://releases.hashicorp.com/terraform-provider-google/$V"
  baixar_conferido "$U" "terraform-provider-google_${V}_${ARCH}.zip" "terraform-provider-google_${V}_SHA256SUMS" "$TMP/p.zip"
  mkdir -p "$D" && unzip -o -q "$TMP/p.zip" -d "$D"
  echo "provider google $V instalado em $D"
fi

if command -v checkov >/dev/null; then
  echo "checkov: ok ($(checkov --version))"
else
  pip install -q checkov && echo "checkov instalado: $(checkov --version)"
fi

echo
echo "Ferramentas que continuam ausentes (ficam NÃO VERIFICADO para todas as versões):"
for f in sqlfluff gitleaks tflint; do command -v "$f" >/dev/null || echo "  - $f"; done
