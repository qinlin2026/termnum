#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
make
cargo build --release
cp target/release/libtermnum_fmt.so ./libtermnum_fmt.so
python3 termnum.py
