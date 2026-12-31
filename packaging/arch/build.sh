#!/usr/bin/env bash
# Construye el commit local sin pedir credenciales de GitHub a makepkg.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $(uname -sm) != "Linux x86_64" || $EUID == 0 ]]; then
    echo "Ejecuta como usuario normal en Linux x86_64." >&2
    exit 1
fi
for tool in makepkg cargo rustc cmake ninja python; do
    if ! command -v "$tool" >/dev/null; then
        echo "Falta $tool. Revisa packaging/arch/README.md." >&2
        exit 1
    fi
done
revision=$(git rev-parse --verify HEAD)
export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH=$(git show -s --format=%ct "$revision")
version="r$SOURCE_DATE_EPOCH.g${revision:0:12}"
mkdir -p target/arch
work=$(mktemp -d "$PWD/target/arch/$version.XXXXXX")
echo "Compilando $revision. Solo se incluye el contenido del commit." >&2
git archive --prefix=vrs/ "$revision" Cargo.toml Cargo.lock crates qt examples/aurora \
    parity/contrast scripts packaging/recovery > "$work/vrs-$version.tar"
checksum=$(sha256sum < "$work/vrs-$version.tar")
sed -e "s/@VERSION@/$version/g" -e "s/@SHA256@/${checksum%% *}/g" \
    packaging/arch/PKGBUILD.in > "$work/PKGBUILD"
cd "$work"
export PKGDEST="$work" PKGEXT=.pkg.tar.zst
export CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-4}"
makepkg --check --clean >&2
package=$(makepkg --packagelist)
test -s "$package"
sha256sum "$(basename "$package")" | tee "$package.sha256" >&2
printf '%s\n' "$package"
