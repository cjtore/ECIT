import ECIT.Triad
import ECIT.RelationalTime
import ECIT.Models
import ECIT.Persistence
import ECIT.TEEA

/-!
# ECIT — Auditoría de Axiomas

Este módulo imprime los axiomas utilizados por los teoremas T1–T11 durante `lake build`
para confirmar que solo dependen de los axiomas estándar de Lean 4
(`propext`, `Classical.choice`, `Quot.sound`) y no contienen `sorryAx`.
-/

#print axioms ECIT.relationalTime_strictMono
#print axioms ECIT.relationalTime_bounds
#print axioms ECIT.invariant_subgroup_preserves_context
#print axioms ECIT.exists_noncommutative_ice
#print axioms ECIT.exists_min_context
#print axioms ECIT.force_eq_neg_deriv_R
#print axioms ECIT.persistence_nonneg
#print axioms ECIT.persistence_mono_time
#print axioms ECIT.truth_singularity_disjoint
#print axioms ECIT.trans_substrate_truth_invariance
#print axioms ECIT.holographic_bound_strengthening
