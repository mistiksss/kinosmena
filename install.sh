#!/bin/bash
set -euo pipefail
export LC_ALL=C.UTF-8
repo=https://github.com/mistiksss/kinosmena.git
base=${KINO_HOME:-"$HOME/.local/share/kinosmena"}
mkdir -p "$base"/{bin,releases}
base=$(cd "$base" && pwd)
if [[ ${KINO_SKIP_APT:-0} != 1 ]]; then
    sudo apt update
    sudo apt install -y git ca-certificates curl python3 openssl nodejs
fi
release=$(mktemp -d "$base/releases/run-XXXXXXXX")
git clone --depth 1 --branch main "$repo" "$release"
cd "$release"
work="$release/.runtime"
mkdir -p "$work"
version=1.19.6
case "$(uname -m)" in
    x86_64) pkg=opencode-linux-x64-baseline
        expected='514i1cj8ZGcgQKXg3EqAe2YVV5ID7EK3u6LuIqsSPhpVnWDwWjiJejYzhOWHbRMYpfbVbt6DHabs9BUbwHn7zg==' ;;
    aarch64) pkg=opencode-linux-arm64
        expected='WnlZe6BgxKMeauniWrfiKNSq2tkz4FGwAdsBMeN5WPwsxURVu6Qm2eQuv1SvmJYGEmNKxyVfX3m1worvcP+c9Q==' ;;
    *) echo 'Требуется amd64 или arm64'; exit 1 ;;
esac
archive="$base/$pkg-$version.tgz"
verified() {
    [[ -f "$archive" ]] && [[ $(openssl dgst -sha512 -binary "$archive" | openssl base64 -A) == "$expected" ]]
}
if ! verified; then
    curl -fLsS --http1.1 --max-time 240 --retry 2 "https://registry.npmjs.org/$pkg/-/$pkg-$version.tgz" -o "$archive"
    verified || { echo 'Ошибка SHA-512'; exit 1; }
fi
tar -xzf "$archive" -C "$work" package/bin/opencode
install -m 755 "$work/package/bin/opencode" "$base/bin/opencode"
cp -R .opencode "$work/"
cp scripts/agent.json "$work/opencode.json"
echo "OpenCode $version · opencode/deepseek-v4.1-flash-free"
test_app() {
    python3 -m unittest discover -s tests && node tests/schedule.cjs
}
if python3 scripts/agent.py "$work" "$base/bin/opencode" &&
   python3 scripts/integrate.py "$work/answer.md" && test_app; then
    echo 'Установлены модули OpenCode / DeepSeek' | tee "$work/status"
else
    echo 'Сбой агента или проверки. Используются модули Git. Этап ИИ не пройден.' | tee "$work/status"
    git restore -- festival/demo.py festival/planner.py static/schedule.js
    test_app
fi
echo "Журнал установки: $work"
ln -sfnT "$release" "$base/current"
exec python3 -u server.py --db "$base/festival.sqlite" --port "${PORT:-8000}"
