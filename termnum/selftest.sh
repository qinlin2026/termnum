#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
echo "== selftest =="
python3 termnum.py -c "1+1" | grep -q "2"
python3 termnum.py -c "color #FF8800" | grep -q "FFFF8800"
python3 termnum.py -c "ai 10 16" | grep -q "5242880"
python3 termnum.py -c "mem 4MB" | grep -q "1024"
python3 termnum.py -c "char A" | grep -q "65"
echo "all basic tests ok"
