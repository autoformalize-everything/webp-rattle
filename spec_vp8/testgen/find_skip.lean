/-! The search that found img/made_skip_*.vp8: run after Common.lean, as gen.sh does for the generators. -/

def main : IO Unit := do
  let b0 ← readFrame "webp-rattle/spec_vp8/testgen/img/very_short_as_32x32.vp8"
  let mut found := 0
  for seed in [0:6000] do
    let r := rnd (7000 + seed) 4
    let p1 := 10 + r.get! 0 % 36
    let p2 := 10 + r.get! 2 % 36
    let x := (b0.set! p1.toNat (r.get! 1)).set! p2.toNat (r.get! 3)
    let .ok H := decodeHeaders specPrims x | continue
    if !H.ent.coeffSkipEnabled || H.lf.level == 0 then continue
    let c := 2
    let (mbi, d) := runB (modemvProcessRow specPrims H.seg H.ent (Array.replicate c MbInfo.zero) c) H.bool
    let (mbi2, _) := runB (modemvProcessRow specPrims H.seg H.ent mbi c) d
    let all := mbi ++ mbi2
    let nskip := (all.filter (·.skipCoeff)).size
    let skipNotB := (all.filter fun m => m.skipCoeff && m.yMode != 4).size
    if nskip ≥ 1 && nskip ≤ 3 && skipNotB ≥ 1 then
      let .ok f := decode x | continue
      let distinct := (f.y.toList.eraseDups).length
      IO.println s!"seed {seed}: skip {all.map (·.skipCoeff)} ymode {all.map (·.yMode)} lf {H.lf.level} simple {H.lf.useSimple} sharp {H.lf.sharpness} seg {H.seg.enabled} parts {H.parts.size} distinct y {distinct}"
      found := found + 1
      if distinct > 40 && found < 40 then
        IO.FS.writeBinFile s!"/tmp/claude-1000/s/923691727737/scratchpad/skip_{seed}.vp8" x
    if found ≥ 12 then break
