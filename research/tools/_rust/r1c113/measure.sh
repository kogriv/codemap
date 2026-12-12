#!/usr/bin/env bash
# Run in a fresh work directory with absolute paths for both CLIs and the byte archive.
set -euo pipefail
harness=$(cd "$(dirname "$0")" && pwd)
job=$PWD
: "${CG:?}" "${GN:?}" "${BYTES_ARCHIVE:?}"
export CARGO_NET_OFFLINE=true
export CODEGRAPH_TELEMETRY=0 GITNEXUS_TELEMETRY=0 DO_NOT_TRACK=1 NO_COLOR=1
export GITNEXUS_HOME="$job/home/gitnexus"
mkdir -p home out cases/bytes index
echo "fc652a48c352aef3ea3aed32080501cf3ef6ed5da78602a020c991775b0aff04  $BYTES_ARCHIVE" | sha256sum -c -
tar -xzf "$BYTES_ARCHIVE" -C cases/bytes --strip-components=1 bytes-1.12.1/src
cat > cases/bytes/Cargo.toml <<'EOF'
[package]
name = "bytes"
version = "1.12.1"
edition = "2021"
[features]
default = ["std"]
std = []
EOF
python3 "$harness/fixtures.py" cases
rustc --version
cargo-modules --version
HOME="$job/home" "$CG" --version
HOME="$job/home" "$GN" --version
for path in cases/*/; do
    name=$(basename "$path")
    out="$job/out/$name"
    echo "Measuring $name"
    (
        cd "$path"
        export CARGO_TARGET_DIR="$job/target/$name"
        cargo check --lib --offline >"$out.check" 2>&1
        if [[ "$name" == qualified-* ]]; then
            rustc --edition 2021 --crate-name cycle_probe --crate-type lib --emit mir \
                src/lib.rs -o "$out.mir"
            grep -q ' = parent_value()' "$out.mir"
            grep -q ' = child_value()' "$out.mir"
        fi
        for n in 1 2; do
            cargo-modules dependencies --lib --no-sysroot >"$out.$n.dot" 2>"$out.$n.err"
        done
    )
    for tool in cg gn; do
        dest="$job/index/$tool-$name"
        mkdir "$dest"
        cp -R "$path/src" "$path/Cargo.toml" "$dest/"
        (
            cd "$dest"
            export HOME="$job/home"
            if [[ "$tool" == cg ]]; then
                "$CG" init --yes --local-only "$dest" >"$out.cg.log" 2>&1
                cmd=("$CG" cycles --json "$dest")
            else
                "$GN" analyze "$dest" --skip-git --index-only --skip-fts --name "rust-$name" --workers 4 >"$out.gn.log" 2>&1
                cmd=("$GN" check --cycles --json -r "rust-$name")
            fi
            for n in 1 2; do
                rc=0
                "${cmd[@]}" >"$out.$tool.$n.json" 2>"$out.$tool.$n.err" || rc=$?
                echo "$rc" >"$out.$tool.$n.rc"
                if ((rc > 1)); then cat "$out.$tool.$n.err"; exit "$rc"; fi
                if [[ "$tool" == gn ]]; then
                    "$GN" cypher -r "rust-$name" -l 5000 \
                        "MATCH (a)-[r]->(b) WHERE r.type = 'IMPORTS' RETURN a.filePath AS fa, b.filePath AS fb" \
                        >"$out.imports.$n.json" 2>"$out.imports.$n.err"
                fi
            done
        )
    done
    echo "$name exits $(cat "$out.cg.1.rc") / $(cat "$out.gn.1.rc")"
done
python3 "$harness/collect.py" "$job" > "$job/results.json"
