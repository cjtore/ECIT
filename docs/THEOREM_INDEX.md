---
title: "Índice Maestro de Teoremas Verificados en Lean 4 (T1–T36)"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Índice Maestro de Teoremas Verificados en Lean 4 (T1–T36)

Todos los resultados listados compilan en **Lean `v4.14.0` + Mathlib `v4.14.0`** con cero `sorryAx`, cero axiomas propios y auditoría automática en [`ECIT/Audit.lean`](../formalization/ECIT/Audit.lean#L19). Los hipervínculos se verifican automáticamente en cada ejecución mediante `scripts/verify_theorem_links.py`.

| ID | Capa / Dominio | Teorema en Lean 4 | Axiomas | Auditoría | Documento teórico |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T1** | Tiempo Relacional | [`relationalTime_strictMono`](../formalization/ECIT/RelationalTime.lean#L80) | Estándar (`propext`, `Classical.choice`, `Quot.sound`) | [`Audit.lean#L19`](../formalization/ECIT/Audit.lean#L19) | `SPEC_FORMAL.md` |
| **T2** | Tiempo Relacional | [`relationalTime_bounds`](../formalization/ECIT/RelationalTime.lean#L99) | Estándar | [`Audit.lean#L20`](../formalization/ECIT/Audit.lean#L20) | `SPEC_FORMAL.md` |
| **T3** | Tríada ICE / ASMB | [`invariant_subgroup_preserves_context`](../formalization/ECIT/Triad.lean#L62) | `propext`, `Quot.sound` | [`Audit.lean#L21`](../formalization/ECIT/Audit.lean#L21) | `SPEC_FORMAL.md` |
| **T4** | Tríada ICE | [`exists_noncommutative_ice`](../formalization/ECIT/Triad.lean#L82) | **Ninguno (0 axiomas)** | [`Audit.lean#L22`](../formalization/ECIT/Audit.lean#L22) | `SPEC_FORMAL.md` |
| **T5** | Tríada ICE | [`exists_min_context`](../formalization/ECIT/Triad.lean#L94) | Estándar | [`Audit.lean#L23`](../formalization/ECIT/Audit.lean#L23) | `SPEC_FORMAL.md` |
| **T6a** | Modelos / Fuerza | [`force_eq_neg_deriv_R`](../formalization/ECIT/Models.lean#L35) | Estándar | [`Audit.lean#L24`](../formalization/ECIT/Audit.lean#L24) | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) |
| **T6b** | Modelos / Fuerza | [`equilibrium_iff_force_zero`](../formalization/ECIT/Models.lean#L52) | Estándar | — | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) |
| **T7a** | Persistencia | [`persistence_nonneg`](../formalization/ECIT/Persistence.lean#L42) | Estándar | [`Audit.lean#L25`](../formalization/ECIT/Audit.lean#L25) | [`teea.md`](../theory/teea/teea.md) |
| **T7b** | Persistencia | [`persistence_zero_ideal`](../formalization/ECIT/Persistence.lean#L56) | Estándar | — | [`teea.md`](../theory/teea/teea.md) |
| **T8** | Persistencia | [`persistence_mono_time`](../formalization/ECIT/Persistence.lean#L68) | Estándar | [`Audit.lean#L26`](../formalization/ECIT/Audit.lean#L26) | [`teea.md`](../theory/teea/teea.md) |
| **T9** | TEEA / Verdad | [`truth_singularity_disjoint`](../formalization/ECIT/TEEA.lean#L41) | Estándar | [`Audit.lean#L27`](../formalization/ECIT/Audit.lean#L27) | [`teea.md`](../theory/teea/teea.md) |
| **T10** | TEEA / ARS | [`trans_substrate_truth_invariance`](../formalization/ECIT/TEEA.lean#L58) | Estándar | [`Audit.lean#L28`](../formalization/ECIT/Audit.lean#L28) | [`teea.md`](../theory/teea/teea.md) |
| **T11** | TEEA / AUH | [`holographic_bound_strengthening`](../formalization/ECIT/TEEA.lean#L82) | Estándar | [`Audit.lean#L29`](../formalization/ECIT/Audit.lean#L29) | [`teea.md`](../theory/teea/teea.md) |
| **T12** | Dinámica PCP | [`pcp_dissipation_rate`](../formalization/ECIT/PCP.lean#L35) | Estándar | [`Audit.lean#L30`](../formalization/ECIT/Audit.lean#L30) | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) |
| **T13** | Dinámica PCP | [`pcp_lyapunov_antitone`](../formalization/ECIT/PCP.lean#L53) | Estándar | [`Audit.lean#L31`](../formalization/ECIT/Audit.lean#L31) | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) |
| **T14a** | MRU | [`embedLevel_injective`](../formalization/ECIT/MRU.lean#L54) | Estándar | [`Audit.lean#L32`](../formalization/ECIT/Audit.lean#L32) | `SPEC_FORMAL.md` |
| **T14b** | MRU | [`universe_ext`](../formalization/ECIT/MRU.lean#L61) | Estándar | — | `SPEC_FORMAL.md` |
| **T15** | MRU | [`mru_universal_property`](../formalization/ECIT/MRU.lean#L70) | Estándar | [`Audit.lean#L33`](../formalization/ECIT/Audit.lean#L33) | `SPEC_FORMAL.md` |
| **T16a** | Fuerza-Energía-Campo | [`relational_energy_rate`](../formalization/ECIT/ForceEnergyField.lean#L30) | Estándar | [`Audit.lean#L34`](../formalization/ECIT/Audit.lean#L34) | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) |
| **T16b** | Fuerza-Energía-Campo | [`relational_energy_monotone`](../formalization/ECIT/ForceEnergyField.lean#L37) | Estándar | [`Audit.lean#L35`](../formalization/ECIT/Audit.lean#L35) | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) |
| **T17a** | Fuerza-Energía-Campo | [`relational_velocity_hasDerivAt`](../formalization/ECIT/ForceEnergyField.lean#L49) | Estándar | [`Audit.lean#L36`](../formalization/ECIT/Audit.lean#L36) | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) |
| **T17b** | Fuerza-Energía-Campo | [`relational_accel_formula`](../formalization/ECIT/ForceEnergyField.lean#L70) | Estándar | [`Audit.lean#L37`](../formalization/ECIT/Audit.lean#L37) | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) |
| **T17c** | Fuerza-Energía-Campo | [`relational_accel_classical_limit`](../formalization/ECIT/ForceEnergyField.lean#L86) | Estándar | — | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) |
| **T18** | Fuerza-Energía-Campo | [`hessian_metric_pos_def_2d`](../formalization/ECIT/ForceEnergyField.lean#L96) | Estándar | [`Audit.lean#L38`](../formalization/ECIT/Audit.lean#L38) | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) |
| **T19** | TEEA / Destilación Ontológica | [`cultural_gauge_invariance_preserves_truth`](../formalization/ECIT/TEEA.lean#L99) | Estándar | [`Audit.lean#L39`](../formalization/ECIT/Audit.lean#L39) | [`teea.md`](../theory/teea/teea.md) |
| **T20** | TEEA / Destilación Ontológica | [`holographic_ood_collapse_rules_out_ontological`](../formalization/ECIT/TEEA.lean#L125) | Estándar | [`Audit.lean#L40`](../formalization/ECIT/Audit.lean#L40) | [`teea.md`](../theory/teea/teea.md) |
| **T21** | TEEA / Resonancia Vertical | [`vertical_propagation_singularity`](../formalization/ECIT/TEEA.lean#L139) | Estándar | [`Audit.lean#L41`](../formalization/ECIT/Audit.lean#L41) | [`teea.md`](../theory/teea/teea.md) |
| **T22** | Navier–Stokes | [`blowup_vanishes_validity_window`](../formalization/ECIT/NavierStokes.lean#L33) | Estándar | [`Audit.lean#L42`](../formalization/ECIT/Audit.lean#L42) | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) |
| **T23** | Navier–Stokes | [`relational_time_slowdown_at_blowup`](../formalization/ECIT/NavierStokes.lean#L50) | Estándar | [`Audit.lean#L43`](../formalization/ECIT/Audit.lean#L43) | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) |
| **T24a** | Navier–Stokes | [`cascade_discharge_nonpos`](../formalization/ECIT/NavierStokes.lean#L68) | Estándar | [`Audit.lean#L44`](../formalization/ECIT/Audit.lean#L44) | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) |
| **T24b** | Navier–Stokes | [`cascade_discharge_strict_neg`](../formalization/ECIT/NavierStokes.lean#L76) | Estándar | [`Audit.lean#L45`](../formalization/ECIT/Audit.lean#L45) | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) |
| **T25** | Navier–Stokes | [`discrete_cascade_telescoping`](../formalization/ECIT/NavierStokes.lean#L87) | Estándar | [`Audit.lean#L46`](../formalization/ECIT/Audit.lean#L46) | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) |
| **T26** | Calibración $\mathcal{R}(t)$ | [`einstein_fluctuation_dissipation_constraint`](../formalization/ECIT/RCalibration.lean#L48) | Estándar | [`Audit.lean#L47`](../formalization/ECIT/Audit.lean#L47) | [`r_calibration/README.md`](../experiments/r_calibration/README.md) |
| **T27** | Calibración $\mathcal{R}(t)$ | [`dimensionless_persistence_scale_invariance`](../formalization/ECIT/RCalibration.lean#L65) | Estándar | [`Audit.lean#L48`](../formalization/ECIT/Audit.lean#L48) | [`r_calibration/README.md`](../experiments/r_calibration/README.md) |
| **T28a** | Ablación $\mathcal{R}(t)$ | [`ablation_alpha_strict_lt`](../formalization/ECIT/RCalibration.lean#L75) | Estándar | [`Audit.lean#L49`](../formalization/ECIT/Audit.lean#L49) | [`r_calibration/README.md`](../experiments/r_calibration/README.md) |
| **T28b** | Ablación $\mathcal{R}(t)$ | [`ablation_beta_strict_lt`](../formalization/ECIT/RCalibration.lean#L82) | Estándar | [`Audit.lean#L50`](../formalization/ECIT/Audit.lean#L50) | [`r_calibration/README.md`](../experiments/r_calibration/README.md) |
| **T28c** | Ablación $\mathcal{R}(t)$ | [`ablation_gamma_strict_lt`](../formalization/ECIT/RCalibration.lean#L89) | Estándar | [`Audit.lean#L51`](../formalization/ECIT/Audit.lean#L51) | [`r_calibration/README.md`](../experiments/r_calibration/README.md) |
| **T29** | Cadenas ICE / Finitud | [`chain_length_bound`](../formalization/ECIT/ICEChains.lean#L31) | Estándar | [`Audit.lean#L52`](../formalization/ECIT/Audit.lean#L52) | [`cadenas_ice.md`](../theory/cadenas_ice/cadenas_ice.md) |
| **T30a** | Cadenas ICE / Subsunción | [`subsumption_chain_preserves_R`](../formalization/ECIT/ICEChains.lean#L47) | Estándar | [`Audit.lean#L53`](../formalization/ECIT/Audit.lean#L53) | [`cadenas_ice.md`](../theory/cadenas_ice/cadenas_ice.md) |
| **T30b** | Cadenas ICE / Subsunción | [`subsumption_chain_injective`](../formalization/ECIT/ICEChains.lean#L54) | Estándar | — | [`cadenas_ice.md`](../theory/cadenas_ice/cadenas_ice.md) |
| **T31a** | Incremento Contextual | [`order_param_bounds`](../formalization/ECIT/ICEChains.lean#L65) | Estándar | [`Audit.lean#L54`](../formalization/ECIT/Audit.lean#L54) | [`incremento_contextual.md`](../theory/incremento_contextual/incremento_contextual.md) |
| **T31b** | Incremento Contextual | [`order_param_pcp_evolution`](../formalization/ECIT/ICEChains.lean#L72) | Estándar | [`Audit.lean#L55`](../formalization/ECIT/Audit.lean#L55) | [`incremento_contextual.md`](../theory/incremento_contextual/incremento_contextual.md) |
| **T32a** | Frontera Estocástica PCP | [`stochastic_trajectory_pcp_violation`](../formalization/ECIT/StochasticSpectralBounds.lean#L46) | Estándar | [`Audit.lean#L56`](../formalization/ECIT/Audit.lean#L56) | [`SPEC_EXTENSION_CAPA11.md`](SPEC_EXTENSION_CAPA11.md) |
| **T32b** | PCP de Ensamble | [`ensemble_pcp_monotone_zero_mean_noise`](../formalization/ECIT/StochasticSpectralBounds.lean#L53) | Estándar | [`Audit.lean#L57`](../formalization/ECIT/Audit.lean#L57) | [`SPEC_EXTENSION_CAPA11.md`](SPEC_EXTENSION_CAPA11.md) |
| **T32c** | Lyapunov KL / Gibbs | [`ensemble_kl_nonneg`](../formalization/ECIT/StochasticSpectralBounds.lean#L71) | Estándar | [`Audit.lean#L58`](../formalization/ECIT/Audit.lean#L58) | [`SPEC_EXTENSION_CAPA11.md`](SPEC_EXTENSION_CAPA11.md) |
| **T33a** | Cascada Directa NS2D | [`direct_cascade_amplitude_growth`](../formalization/ECIT/StochasticSpectralBounds.lean#L98) | Estándar | [`Audit.lean#L59`](../formalization/ECIT/Audit.lean#L59) | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) |
| **T33b** | Coherencia de Fase $\Phi_k$ | [`spectral_phase_coherence_scale_invariant`](../formalization/ECIT/StochasticSpectralBounds.lean#L105) | Estándar | [`Audit.lean#L60`](../formalization/ECIT/Audit.lean#L60) | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) |
| **T33c** | Persistencia Espectral $\Phi_k$ | [`coarse_phase_persistence_dominates_fine`](../formalization/ECIT/StochasticSpectralBounds.lean#L112) | Estándar | [`Audit.lean#L61`](../formalization/ECIT/Audit.lean#L61) | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) |
| **T34a** | Axioma 2 · ASR | [`structural_length_reparam_invariant`](../formalization/ECIT/PrimaryAxioms.lean#L47) | Estándar | [`Audit.lean#L62`](../formalization/ECIT/Audit.lean#L62) | [`ecit_first_paper_es.md`](../paper/Spanish/ecit_first_paper_es.md) |
| **T34b** | Axioma 2 · ASR | [`structural_distance_triangle`](../formalization/ECIT/PrimaryAxioms.lean#L55) | Estándar | [`Audit.lean#L63`](../formalization/ECIT/Audit.lean#L63) | [`ecit_first_paper_es.md`](../paper/Spanish/ecit_first_paper_es.md) |
| **T35a** | Axioma 3 · RQA | [`rqa_commutator_antisymm`](../formalization/ECIT/PrimaryAxioms.lean#L66) | Estándar | [`Audit.lean#L64`](../formalization/ECIT/Audit.lean#L64) | [`ecit_first_paper_es.md`](../paper/Spanish/ecit_first_paper_es.md) |
| **T35b** | Axioma 3 · RQA | [`rqa_commutator_jacobi`](../formalization/ECIT/PrimaryAxioms.lean#L71) | Estándar | [`Audit.lean#L65`](../formalization/ECIT/Audit.lean#L65) | [`ecit_first_paper_es.md`](../paper/Spanish/ecit_first_paper_es.md) |
| **T35c** | Axioma 3 · RQA | [`rqa_uncertainty_lower_bound`](../formalization/ECIT/PrimaryAxioms.lean#L76) | Estándar | [`Audit.lean#L66`](../formalization/ECIT/Audit.lean#L66) | [`ecit_first_paper_es.md`](../paper/Spanish/ecit_first_paper_es.md) |
| **T36a** | Axioma 5 · APC | [`apc_classical_local_limit`](../formalization/ECIT/PrimaryAxioms.lean#L90) | Estándar | [`Audit.lean#L67`](../formalization/ECIT/Audit.lean#L67) | [`ecit_first_paper_es.md`](../paper/Spanish/ecit_first_paper_es.md) |
| **T36b** | Axioma 5 · APC | [`apc_multipole_flux_bound`](../formalization/ECIT/PrimaryAxioms.lean#L99) | Estándar | [`Audit.lean#L68`](../formalization/ECIT/Audit.lean#L68) | [`ecit_first_paper_es.md`](../paper/Spanish/ecit_first_paper_es.md) |
