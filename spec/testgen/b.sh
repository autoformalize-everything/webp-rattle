#!/bin/sh
# build the spec crate with S1's output base; print errors only
cd /var/data/diff-fuzz/webp/webp-rattle
bazel --output_base=/home/null/.cache/bazel/webp-S1 build --symlink_prefix=.out-S1/ //spec:webp_spec > runs_tmp/S1.log 2>&1
echo "exit=$?"
tr '\r' '\n' < runs_tmp/S1.log | grep -vE '^\[|^$|^  \.out-S1|^INFO|^Loading|^Analyzing|^Computing|^Target|^Use --' | head -${1:-80}
