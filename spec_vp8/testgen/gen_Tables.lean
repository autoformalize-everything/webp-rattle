
def U := "tables_compute"

def tbl {α} [A α] (name : String) (t : Array α) : IO Unit := do
  test s!"{name}_length" s!"length {name}" (a t.size) U
  test s!"{name}_is" name (a t) U

def main : IO Unit := do
  tbl "dc_q_lookup" Tables.dcQLookup
  tbl "ac_q_lookup" Tables.acQLookup
  tbl "k_coeff_entropy_update_probs" Tables.kCoeffEntropyUpdateProbs
  tbl "k_default_coeff_probs" Tables.kDefaultCoeffProbs
  tbl "kf_y_mode_probs" Tables.kfYModeProbs
  tbl "kf_uv_mode_probs" Tables.kfUvModeProbs
  tbl "kf_b_mode_probs" Tables.kfBModeProbs
  tbl "kf_y_mode_tree" Tables.kfYModeTree
  tbl "uv_mode_tree" Tables.uvModeTree
  tbl "b_mode_tree" Tables.bModeTree
  tbl "left_context_index" Tables.leftContextIndex
  tbl "above_context_index" Tables.aboveContextIndex
  tbl "zigzag" Tables.zigzag
  tbl "bands_x" Tables.bandsX
  tbl "extrabits_min_val" Tables.extrabitsMinVal
  tbl "extrabits_length" Tables.extrabitsLength
  tbl "extrabits_probs" Tables.extrabitsProbs
