#!/bin/sh
# Rebuilds the generated parts of wip/dsp_dec/specs/Luma4.antt and wip/dsp_dec/proofs/Luma4.antt.
cd "$(dirname "$0")/../.." || exit 2
marker='-- ---- The six predictors that write along diagonals (generated: runs_tmp/P7b/gen.py specs)'
f=wip/dsp_dec/specs/Luma4.antt
n=$(grep -n -F -- "$marker" $f | cut -d: -f1)
head -n "$n" $f > runs_tmp/P7b/Luma4.specs.tmp
echo >> runs_tmp/P7b/Luma4.specs.tmp
python3 runs_tmp/P7b/gen.py specs >> runs_tmp/P7b/Luma4.specs.tmp || exit 1
[ -f runs_tmp/P7b/specs.tail.antt ] && cat runs_tmp/P7b/specs.tail.antt >> runs_tmp/P7b/Luma4.specs.tmp
cp runs_tmp/P7b/Luma4.specs.tmp $f
cat runs_tmp/P7b/proofs.head.antt > wip/dsp_dec/proofs/Luma4.antt
python3 runs_tmp/P7b/gen.py proofs >> wip/dsp_dec/proofs/Luma4.antt || exit 1
[ -f runs_tmp/P7b/proofs.tail.antt ] && cat runs_tmp/P7b/proofs.tail.antt >> wip/dsp_dec/proofs/Luma4.antt
exit 0
