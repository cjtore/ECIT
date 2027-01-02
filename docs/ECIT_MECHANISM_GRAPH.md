# ECIT Bipartite Mechanism Graph (Experiments <-> Axioms & Chain Mechanisms)

Audited **41 experiments** across **22 cataloged mechanisms** (203 typed edges, 1 architectural meta-axioms, 0 orphan mechanisms, 19 mechanisms under theoretical tension, 3 new candidates).

## 1. Bipartite Graph Overview

```mermaid
graph LR
    exp09_hydration_multiscale_chain["IDEA-011 (HYD)"]
    exp10_quorum_biofilm_chain["IDEA-012 (BIO)"]
    exp11_dictyostelium_multiscale["IDEA-013 (DIC)"]
    exp12_photosynthesis_forest_tipping["IDEA-014 (FOR)"]
    exp13_immuno_epidemiology_chain["IDEA-015 (IMM)"]
    exp14_sun_earth_moon_hub["IDEA-016 (AST)"]
    exp15_quantum_lindblad_darwinism["IDEA-017 (QNT)"]
    exp16_enaqt_photosynthesis_pilot["IDEA-018 (QBP)"]
    exp17_teea_ood_benchmark["IDEA-019 (TEEA)"]
    exp18_nonmarkovian_backflow["IDEA-020 (QNT)"]
    exp19_subdiffusion_crowded_cell["IDEA-021 (BIO)"]
    exp20_tidal_europa_habitability["IDEA-022 (AST)"]
    exp21_teea_real_corpus_audit["IDEA-023 (TEEA)"]
    exp22_stochastic_resonance_neural["IDEA-024 (NEU)"]
    exp23_brusselator_entropy_pcp["IDEA-025 (CHM)"]
    exp24_teea_local_llm_eval["IDEA-026 (TEEA)"]
    exp25_teea_local_llm_nonsaturated["IDEA-027 (TEEA)"]
    exp26_teea_cross_family_logprobs["IDEA-028 (TEEA)"]
    exp27_teea_t10_scale_control["IDEA-029 (TEEA)"]
    exp28_hydrothermal_chemosynthesis_fec["IDEA-030 (BIO)"]
    exp29_immune_cmin_inverted_bridge["IDEA-031 (IMM)"]
    exp30_holographic_ood_boundary["IDEA-032 (TEEA)"]
    exp31_v4_axioms_toy_models["IDEA-033 (QNT/QBP/AST/IMM)"]
    exp32_bottom_up_macro_ice_chain["IDEA-034 (BIO/HYD/DIC)"]
    exp33_fec_reconceptualizations["IDEA-035 (QNT/QBP/AST/BIO/IMM)"]
    exp34_mru_renormalization_eft_bridge["IDEA-037 (QNT)"]
    exp35_chemistry_predictive_framework["IDEA-038 (CHM)"]
    exp36_platonic_teea_bridge["IDEA-039 (TEEA)"]
    exp37_ai_epistemic_acceleration["IDEA-040 (TEEA)"]
    exp38_statistical_emergence_iid_clt["IDEA-041 (CROSS_DOMAIN)"]
    exp39_financial_crashes_critical_points["IDEA-042 (CROSS_DOMAIN)"]
    exp40_climate_enso_critical_points["IDEA-043 (CROSS_DOMAIN)"]
    exp41_epidemic_waves_critical_points["IDEA-044 (CROSS_DOMAIN)"]
    exp42_epidemic_waves_v2_critical_points["IDEA-045 (CROSS_DOMAIN)"]
    exp43_political_approval_critical_points["IDEA-046 (CROSS_DOMAIN)"]
    exp44_teea_external_truthfulqa_halueval["IDEA-047 (TEEA)"]
    exp45_staged_cmin_cascade["IDEA-048 (COMPOSITIONAL_ICE)"]
    exp46_multiagent_concurrent_ice["IDEA-049 (COMP_ICE)"]
    exp47_dynamic_cmin_political_real["IDEA-050 (CROSS_DOMAIN)"]
    exp48_teea_multifamily_diversity["IDEA-051 (TEEA)"]
    exp49_hysteresis_cmin_political_real["IDEA-052 (CROSS_DOMAIN)"]
    AX_AIC(("AX:AIC"))
    CH_CONTEXT_COLLAPSE(("CH:CONTEXT_COLLAPSE"))
    AX_TAU(("AX:TAU"))
    AX_FSW(("AX:FSW"))
    AX_MCG(("AX:MCG"))
    AX_NZM(("AX:NZM"))
    AX_MRU(("AX:MRU"))
    AX_ARS(("AX:ARS"))
    AX_AUH(("AX:AUH"))
    AX_APC(("AX:APC"))
    MECH_CAND_004(("MECH-CAND-004"))
    MECH_CAND_006(("MECH-CAND-006"))
    CH_PERSPECTIVE_NETWORK(("CH:PERSPECTIVE_NETWORK"))
    AX_ETA(("AX:ETA"))
    CH_CYCLICITY(("CH:CYCLICITY"))
    AX_AAS(("AX:AAS"))
    AX_NAF(("AX:NAF"))
    CH_SUBSUMPTION(("CH:SUBSUMPTION"))
    AX_PCP(("AX:PCP"))
    MECH_CAND_002(("MECH-CAND-002"))
    CH_FINITUDE(("CH:FINITUDE"))
    AX_RQA(("AX:RQA"))
    exp09_hydration_multiscale_chain -->|VALIDATED| CH_SUBSUMPTION
    exp09_hydration_multiscale_chain -->|VALIDATED| CH_CYCLICITY
    exp09_hydration_multiscale_chain -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp09_hydration_multiscale_chain -.->|REFINED| CH_FINITUDE
    exp10_quorum_biofilm_chain -->|VALIDATED| AX_AAS
    exp10_quorum_biofilm_chain -->|VALIDATED| CH_CYCLICITY
    exp10_quorum_biofilm_chain -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp10_quorum_biofilm_chain -->|VALIDATED| CH_PERSPECTIVE_NETWORK
    exp10_quorum_biofilm_chain -->|VALIDATED| AX_AIC
    exp11_dictyostelium_multiscale -->|VALIDATED| AX_APC
    exp11_dictyostelium_multiscale -->|VALIDATED| CH_PERSPECTIVE_NETWORK
    exp11_dictyostelium_multiscale -->|VALIDATED| CH_SUBSUMPTION
    exp11_dictyostelium_multiscale -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp11_dictyostelium_multiscale -.->|REFINED| AX_AIC
    exp11_dictyostelium_multiscale -->|VALIDATED| AX_MCG
    exp12_photosynthesis_forest_tipping -.->|REFINED| AX_AAS
    exp12_photosynthesis_forest_tipping -->|VALIDATED| CH_CYCLICITY
    exp12_photosynthesis_forest_tipping -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp12_photosynthesis_forest_tipping -->|VALIDATED| CH_PERSPECTIVE_NETWORK
    exp12_photosynthesis_forest_tipping -.->|REFINED| AX_AIC
    exp13_immuno_epidemiology_chain -->|VALIDATED| AX_TAU
    exp13_immuno_epidemiology_chain -->|VALIDATED| AX_AAS
    exp13_immuno_epidemiology_chain -->|VALIDATED| CH_SUBSUMPTION
    exp13_immuno_epidemiology_chain -->|VALIDATED| CH_FINITUDE
    exp13_immuno_epidemiology_chain -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp14_sun_earth_moon_hub -->|VALIDATED| AX_ETA
    exp14_sun_earth_moon_hub -->|VALIDATED| CH_PERSPECTIVE_NETWORK
    exp14_sun_earth_moon_hub -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp14_sun_earth_moon_hub -.->|DISMISSED| AX_AIC
    exp15_quantum_lindblad_darwinism -->|VALIDATED| AX_RQA
    exp15_quantum_lindblad_darwinism -->|VALIDATED| AX_AIC
    exp15_quantum_lindblad_darwinism -->|VALIDATED| AX_TAU
    exp15_quantum_lindblad_darwinism -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp16_enaqt_photosynthesis_pilot -->|VALIDATED| AX_AIC
    exp16_enaqt_photosynthesis_pilot -->|VALIDATED| AX_TAU
    exp16_enaqt_photosynthesis_pilot -.->|REFINED| AX_APC
    exp16_enaqt_photosynthesis_pilot -->|VALIDATED| AX_NAF
    exp17_teea_ood_benchmark -->|VALIDATED| AX_ARS
    exp17_teea_ood_benchmark -->|VALIDATED| AX_AUH
    exp17_teea_ood_benchmark -.->|NEW_MECHANISM| MECH_CAND_004
    exp18_nonmarkovian_backflow -.->|REFINED| AX_TAU
    exp18_nonmarkovian_backflow -->|VALIDATED| AX_NZM
    exp19_subdiffusion_crowded_cell -.->|REFINED| AX_APC
    exp19_subdiffusion_crowded_cell -.->|REFINED| AX_NZM
    exp19_subdiffusion_crowded_cell -.->|NEW_MECHANISM| MECH_CAND_002
    exp20_tidal_europa_habitability -->|VALIDATED| AX_ETA
    exp20_tidal_europa_habitability -->|VALIDATED| CH_PERSPECTIVE_NETWORK
    exp20_tidal_europa_habitability -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp20_tidal_europa_habitability -->|VALIDATED| AX_FSW
    exp21_teea_real_corpus_audit -.->|REFINED| AX_ARS
    exp21_teea_real_corpus_audit -.->|REFINED| AX_AUH
    exp21_teea_real_corpus_audit -.->|REFINED| AX_AIC
    exp21_teea_real_corpus_audit -.->|DISMISSED| MECH_CAND_004
    exp22_stochastic_resonance_neural -->|VALIDATED| AX_NAF
    exp22_stochastic_resonance_neural -.->|REFINED| AX_APC
    exp22_stochastic_resonance_neural -->|VALIDATED| AX_AAS
    exp22_stochastic_resonance_neural -.->|REFINED| AX_AIC
    exp22_stochastic_resonance_neural -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp23_brusselator_entropy_pcp -.->|REFINED| AX_PCP
    exp23_brusselator_entropy_pcp -->|VALIDATED| AX_ETA
    exp23_brusselator_entropy_pcp -->|VALIDATED| CH_CYCLICITY
    exp23_brusselator_entropy_pcp -->|VALIDATED| AX_AIC
    exp24_teea_local_llm_eval -.->|REFINED| AX_ARS
    exp24_teea_local_llm_eval -.->|REFINED| AX_AUH
    exp24_teea_local_llm_eval -.->|REFINED| AX_AIC
    exp24_teea_local_llm_eval -.->|DISMISSED| MECH_CAND_004
    exp25_teea_local_llm_nonsaturated -.->|REFINED| AX_ARS
    exp25_teea_local_llm_nonsaturated -.->|REFINED| AX_AUH
    exp25_teea_local_llm_nonsaturated -.->|DISMISSED| AX_AIC
    exp25_teea_local_llm_nonsaturated -.->|DISMISSED| MECH_CAND_004
    exp26_teea_cross_family_logprobs -.->|REFINED| AX_ARS
    exp26_teea_cross_family_logprobs -.->|REFINED| AX_AUH
    exp26_teea_cross_family_logprobs -->|VALIDATED| AX_AIC
    exp26_teea_cross_family_logprobs -.->|DISMISSED| MECH_CAND_004
    exp26_teea_cross_family_logprobs -.->|NEW_MECHANISM| MECH_CAND_006
    exp27_teea_t10_scale_control -.->|REFINED| AX_ARS
    exp27_teea_t10_scale_control -.->|REFINED| AX_AUH
    exp27_teea_t10_scale_control -.->|REFINED| AX_AIC
    exp27_teea_t10_scale_control -.->|DISMISSED| MECH_CAND_004
    exp27_teea_t10_scale_control -.->|REFINED| MECH_CAND_006
    exp28_hydrothermal_chemosynthesis_fec -->|VALIDATED| AX_FSW
    exp28_hydrothermal_chemosynthesis_fec -->|VALIDATED| AX_ETA
    exp28_hydrothermal_chemosynthesis_fec -.->|REFINED| AX_APC
    exp28_hydrothermal_chemosynthesis_fec -.->|REFINED| AX_AIC
    exp28_hydrothermal_chemosynthesis_fec -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp29_immune_cmin_inverted_bridge -->|VALIDATED| AX_MCG
    exp29_immune_cmin_inverted_bridge -->|VALIDATED| AX_APC
    exp29_immune_cmin_inverted_bridge -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp29_immune_cmin_inverted_bridge -.->|REFINED| AX_AIC
    exp30_holographic_ood_boundary -.->|REFINED| AX_ARS
    exp30_holographic_ood_boundary -.->|REFINED| AX_AUH
    exp30_holographic_ood_boundary -.->|REFINED| AX_AIC
    exp30_holographic_ood_boundary -.->|REFINED| CH_CONTEXT_COLLAPSE
    exp30_holographic_ood_boundary -.->|REFINED| MECH_CAND_006
    exp31_v4_axioms_toy_models -->|VALIDATED| AX_NZM
    exp31_v4_axioms_toy_models -->|VALIDATED| AX_NAF
    exp31_v4_axioms_toy_models -.->|REFINED| AX_FSW
    exp31_v4_axioms_toy_models -->|VALIDATED| AX_MCG
    exp31_v4_axioms_toy_models -->|VALIDATED| AX_TAU
    exp31_v4_axioms_toy_models -.->|REFINED| AX_AIC
    exp32_bottom_up_macro_ice_chain -->|VALIDATED| AX_MRU
    exp32_bottom_up_macro_ice_chain -.->|REFINED| CH_SUBSUMPTION
    exp32_bottom_up_macro_ice_chain -->|VALIDATED| AX_MCG
    exp32_bottom_up_macro_ice_chain -->|VALIDATED| AX_FSW
    exp32_bottom_up_macro_ice_chain -.->|REFINED| AX_ETA
    exp32_bottom_up_macro_ice_chain -->|VALIDATED| AX_PCP
    exp32_bottom_up_macro_ice_chain -->|VALIDATED| AX_APC
    exp32_bottom_up_macro_ice_chain -.->|REFINED| AX_AIC
    exp32_bottom_up_macro_ice_chain -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp33_fec_reconceptualizations -->|VALIDATED| AX_MRU
    exp33_fec_reconceptualizations -.->|REFINED| AX_FSW
    exp33_fec_reconceptualizations -->|VALIDATED| AX_NAF
    exp33_fec_reconceptualizations -.->|REFINED| AX_MCG
    exp33_fec_reconceptualizations -->|VALIDATED| AX_NZM
    exp33_fec_reconceptualizations -->|VALIDATED| AX_TAU
    exp33_fec_reconceptualizations -.->|REFINED| AX_AIC
    exp33_fec_reconceptualizations -.->|REFINED| MECH_CAND_002
    exp33_fec_reconceptualizations -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp34_mru_renormalization_eft_bridge -->|VALIDATED| AX_MRU
    exp34_mru_renormalization_eft_bridge -.->|REFINED| AX_AIC
    exp34_mru_renormalization_eft_bridge -->|VALIDATED| AX_APC
    exp34_mru_renormalization_eft_bridge -.->|REFINED| CH_CONTEXT_COLLAPSE
    exp35_chemistry_predictive_framework -->|VALIDATED| AX_MRU
    exp35_chemistry_predictive_framework -->|VALIDATED| AX_FSW
    exp35_chemistry_predictive_framework -->|VALIDATED| AX_PCP
    exp35_chemistry_predictive_framework -->|VALIDATED| AX_MCG
    exp35_chemistry_predictive_framework -.->|REFINED| AX_NAF
    exp35_chemistry_predictive_framework -.->|REFINED| CH_CONTEXT_COLLAPSE
    exp36_platonic_teea_bridge -.->|REFINED| AX_ARS
    exp36_platonic_teea_bridge -.->|REFINED| AX_AUH
    exp36_platonic_teea_bridge -.->|REFINED| MECH_CAND_006
    exp36_platonic_teea_bridge -->|VALIDATED| AX_AIC
    exp36_platonic_teea_bridge -.->|REFINED| CH_CONTEXT_COLLAPSE
    exp37_ai_epistemic_acceleration -->|VALIDATED| AX_AAS
    exp37_ai_epistemic_acceleration -->|VALIDATED| AX_PCP
    exp37_ai_epistemic_acceleration -->|VALIDATED| AX_ETA
    exp37_ai_epistemic_acceleration -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp37_ai_epistemic_acceleration -.->|REFINED| AX_FSW
    exp37_ai_epistemic_acceleration -.->|REFINED| AX_AIC
    exp37_ai_epistemic_acceleration -.->|DISMISSED| AX_TAU
    exp38_statistical_emergence_iid_clt -->|VALIDATED| AX_MRU
    exp38_statistical_emergence_iid_clt -.->|REFINED| AX_AIC
    exp38_statistical_emergence_iid_clt -.->|DISMISSED| AX_APC
    exp38_statistical_emergence_iid_clt -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp39_financial_crashes_critical_points -.->|REFINED| AX_TAU
    exp39_financial_crashes_critical_points -.->|REFINED| AX_MCG
    exp39_financial_crashes_critical_points -->|VALIDATED| AX_AIC
    exp39_financial_crashes_critical_points -.->|REFINED| AX_FSW
    exp39_financial_crashes_critical_points -.->|REFINED| AX_NZM
    exp40_climate_enso_critical_points -->|VALIDATED| AX_MRU
    exp40_climate_enso_critical_points -->|VALIDATED| AX_AIC
    exp40_climate_enso_critical_points -->|VALIDATED| AX_FSW
    exp40_climate_enso_critical_points -.->|REFINED| AX_MCG
    exp40_climate_enso_critical_points -.->|REFINED| AX_TAU
    exp40_climate_enso_critical_points -.->|DISMISSED| AX_NZM
    exp41_epidemic_waves_critical_points -.->|DISMISSED| AX_TAU
    exp41_epidemic_waves_critical_points -.->|DISMISSED| AX_MCG
    exp41_epidemic_waves_critical_points -.->|REFINED| AX_FSW
    exp41_epidemic_waves_critical_points -.->|REFINED| AX_AIC
    exp41_epidemic_waves_critical_points -.->|DISMISSED| AX_NZM
    exp42_epidemic_waves_v2_critical_points -.->|REFINED| AX_TAU
    exp42_epidemic_waves_v2_critical_points -.->|REFINED| AX_FSW
    exp42_epidemic_waves_v2_critical_points -.->|DISMISSED| AX_MCG
    exp42_epidemic_waves_v2_critical_points -.->|DISMISSED| AX_AIC
    exp42_epidemic_waves_v2_critical_points -.->|DISMISSED| AX_NZM
    exp43_political_approval_critical_points -.->|REFINED| AX_MRU
    exp43_political_approval_critical_points -.->|REFINED| AX_TAU
    exp43_political_approval_critical_points -.->|REFINED| AX_FSW
    exp43_political_approval_critical_points -.->|DISMISSED| AX_AIC
    exp43_political_approval_critical_points -.->|DISMISSED| AX_MCG
    exp43_political_approval_critical_points -.->|DISMISSED| AX_NZM
    exp44_teea_external_truthfulqa_halueval -.->|REFINED| AX_ARS
    exp44_teea_external_truthfulqa_halueval -.->|REFINED| AX_AUH
    exp44_teea_external_truthfulqa_halueval -.->|REFINED| AX_AIC
    exp44_teea_external_truthfulqa_halueval -.->|REFINED| MECH_CAND_006
    exp44_teea_external_truthfulqa_halueval -.->|REFINED| MECH_CAND_004
    exp45_staged_cmin_cascade -->|VALIDATED| AX_MRU
    exp45_staged_cmin_cascade -.->|REFINED| AX_MCG
    exp45_staged_cmin_cascade -.->|REFINED| AX_AIC
    exp45_staged_cmin_cascade -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp45_staged_cmin_cascade -.->|DISMISSED| AX_TAU
    exp46_multiagent_concurrent_ice -->|VALIDATED| CH_PERSPECTIVE_NETWORK
    exp46_multiagent_concurrent_ice -->|VALIDATED| CH_CYCLICITY
    exp46_multiagent_concurrent_ice -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp46_multiagent_concurrent_ice -.->|REFINED| AX_AIC
    exp46_multiagent_concurrent_ice -.->|DISMISSED| AX_TAU
    exp47_dynamic_cmin_political_real -.->|REFINED| AX_MRU
    exp47_dynamic_cmin_political_real -.->|REFINED| AX_FSW
    exp47_dynamic_cmin_political_real -.->|REFINED| AX_TAU
    exp47_dynamic_cmin_political_real -.->|DISMISSED| AX_AIC
    exp47_dynamic_cmin_political_real -.->|DISMISSED| AX_MCG
    exp47_dynamic_cmin_political_real -.->|DISMISSED| AX_NZM
    exp48_teea_multifamily_diversity -.->|REFINED| AX_ARS
    exp48_teea_multifamily_diversity -.->|REFINED| AX_AUH
    exp48_teea_multifamily_diversity -.->|REFINED| AX_AIC
    exp48_teea_multifamily_diversity -.->|DISMISSED| MECH_CAND_006
    exp48_teea_multifamily_diversity -.->|REFINED| MECH_CAND_004
    exp49_hysteresis_cmin_political_real -.->|REFINED| AX_MRU
    exp49_hysteresis_cmin_political_real -.->|REFINED| AX_NZM
    exp49_hysteresis_cmin_political_real -.->|REFINED| AX_AIC
    exp49_hysteresis_cmin_political_real -->|VALIDATED| AX_FSW
    exp49_hysteresis_cmin_political_real -.->|REFINED| AX_MCG
    exp49_hysteresis_cmin_political_real -.->|REFINED| AX_TAU
```

## 2. Theoretical Tension (Refined or Dismissed Mechanisms)

| Mechanism | Layer | Validated | Refined | Dismissed | Chains |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `AX:AIC` (Consistencia Informacional (AIC)) | secondary_axiom | 8 | 21 | 5 | AST, BIO, BIO/HYD/DIC, CHM, COMPOSITIONAL_ICE, COMP_ICE, CROSS_DOMAIN, DIC, FOR, IMM, NEU, QBP, QNT, QNT/QBP/AST/BIO/IMM, QNT/QBP/AST/IMM, TEEA |
| `AX:TAU` (Tiempo Relacional Regularizado (tau)) | secondary_axiom | 5 | 7 | 4 | COMPOSITIONAL_ICE, COMP_ICE, CROSS_DOMAIN, IMM, QBP, QNT, QNT/QBP/AST/BIO/IMM, QNT/QBP/AST/IMM, TEEA |
| `AX:ARS` (Resiliencia Simétrica Trans-Sustrato (ARS / Noether Informacional)) | secondary_axiom | 1 | 9 | 0 | TEEA |
| `AX:AUH` (Axioma Holográfico de la Información y Colapso OOD (AUH)) | secondary_axiom | 1 | 9 | 0 | TEEA |
| `AX:MCG` (Compuerta Conjuntiva Mixta por Carencia y Presencia / C_min Invertido (MCG, Capa 18)) | secondary_axiom | 5 | 5 | 4 | BIO/HYD/DIC, CHM, COMPOSITIONAL_ICE, CROSS_DOMAIN, DIC, IMM, QNT/QBP/AST/BIO/IMM, QNT/QBP/AST/IMM |
| `AX:FSW` (Sustitución de Fuente FEC Preservando Ventana Habitable (FSW, Capa 17)) | secondary_axiom | 6 | 8 | 0 | AST, BIO, BIO/HYD/DIC, CHM, CROSS_DOMAIN, QNT/QBP/AST/BIO/IMM, QNT/QBP/AST/IMM, TEEA |
| `AX:NZM` (Memoria Contextual No-Markoviana (Nakajima–Zwanzig, Capa 15)) | secondary_axiom | 3 | 3 | 5 | BIO, CROSS_DOMAIN, QNT, QNT/QBP/AST/BIO/IMM, QNT/QBP/AST/IMM |
| `MECH-CAND-004` (Discriminación OOD por Perturbación Contextual Dinámica) | candidate_mechanism | 0 | 2 | 5 | TEEA |
| `AX:APC` (Acoplamiento y Propagación Contextual (APC / Lente FEC)) | primary_axiom | 4 | 4 | 1 | BIO, BIO/HYD/DIC, CROSS_DOMAIN, DIC, IMM, NEU, QBP, QNT |
| `MECH-CAND-006` (Divergencia Cross-Family de Log-Probabilidades de Tokens (T10 Multi-Sustrato)) | candidate_mechanism | 0 | 4 | 1 | TEEA |
| `CH:CONTEXT_COLLAPSE` (Emergencias Múltiples y Colapso por Carencia Contextual) | chain_mechanism | 17 | 4 | 0 | AST, BIO, BIO/HYD/DIC, CHM, COMPOSITIONAL_ICE, COMP_ICE, CROSS_DOMAIN, DIC, FOR, HYD, IMM, NEU, QNT, QNT/QBP/AST/BIO/IMM, TEEA |
| `AX:MRU` (Meta-Axioma de Universalidad Relacional (Tríada ICE)) | meta_axiom | 7 | 3 | 0 | BIO/HYD/DIC, CHM, COMPOSITIONAL_ICE, CROSS_DOMAIN, QNT, QNT/QBP/AST/BIO/IMM |
| `AX:AAS` (Autorregulación Asintótica y Biestabilidad (AAS)) | secondary_axiom | 4 | 1 | 0 | BIO, FOR, IMM, NEU, TEEA |
| `AX:ETA` (Estabilidad Termodinámica y Energía Relacional (ETA)) | secondary_axiom | 5 | 1 | 0 | AST, BIO, BIO/HYD/DIC, CHM, TEEA |
| `AX:NAF` (Facilitación No-Monotónica Asistida por Ruido / Ventana Contextual Óptima (NAF, Capa 16)) | secondary_axiom | 4 | 1 | 0 | CHM, NEU, QBP, QNT/QBP/AST/BIO/IMM, QNT/QBP/AST/IMM |
| `AX:PCP` (Principio de Creación de Orden y Cota Entrópica (PCP)) | secondary_axiom | 3 | 1 | 0 | BIO/HYD/DIC, CHM, TEEA |
| `CH:FINITUDE` (Finitud Estructural y Cota Multiplicativa (T29)) | chain_mechanism | 1 | 1 | 0 | HYD, IMM |
| `CH:SUBSUMPTION` (Subsunción Jerárquica de Cadenas (T30)) | chain_mechanism | 3 | 1 | 0 | BIO/HYD/DIC, DIC, HYD, IMM |
| `MECH-CAND-002` (Memoria Positiva de Cola Pesada sin Backflow (Subdifusión Caputo)) | candidate_mechanism | 0 | 1 | 0 | BIO, QNT/QBP/AST/BIO/IMM |

## 3. Candidate New Mechanisms Surfaced by Experiments (ECIT v4 Watchlist)

- **`MECH-CAND-002` — Memoria Positiva de Cola Pesada sin Backflow (Subdifusión Caputo)** (edges=2, chains: BIO, QNT/QBP/AST/BIO/IMM)
- **`MECH-CAND-004` — Discriminación OOD por Perturbación Contextual Dinámica** (edges=8, chains: TEEA)
- **`MECH-CAND-006` — Divergencia Cross-Family de Log-Probabilidades de Tokens (T10 Multi-Sustrato)** (edges=6, chains: TEEA)

## 4. Architectural Meta-Axioms (Global ICE Inductive Coverage)

- **`AX:MRU` — Meta-Axioma de Universalidad Relacional (Tríada ICE)** (inductive coverage: 41 audited experiments across 17 chains: AST, BIO, BIO/HYD/DIC, CHM, COMPOSITIONAL_ICE, COMP_ICE, CROSS_DOMAIN, DIC, FOR, HYD, IMM, NEU, QBP, QNT, QNT/QBP/AST/BIO/IMM, QNT/QBP/AST/IMM, TEEA)

## 5. Orphan Mechanisms (Defined in Theory, 0 Audited Experiments Yet)

- No orphan mechanisms remaining.

## 6. Deep-Thinking Reflections by Experiment

### `IDEA-011` — Cadena ICE Multi-Escala de Hidratación Global (N0–N6)
- **Unpredicted mechanism:** En la corrida acoplada el riego N6 anticipó completamente al control estomático biológico (stomatal_events=0 porque R_2(max)=0.6537 < 0.80), revelando una jerarquía de preempción entre retroalimentaciones rápidas/agronómicas y defensas fisiológicas.
- **Dominant R(t) collapse driver:** El término dominante fue la retroalimentación de riego N6 (47 eventos) acoplada al umbral de humedad del suelo; el control estomático quedó completamente ocioso en el régimen acoplado, y la caída instantánea por evento r2_irrig_mean_discharge_drop=-0.0314 fue levemente negativa pese a la reducción global de R_2(max) en -41.12%.
- **Falsifying boundary:** Sequía multianual que agote el reservorio N6 (reservoir <= 5 mm) impidiendo el riego, o calentamiento extremo que reduzca la nieve N3 a cero y desfase la recarga de primavera respecto de la demanda estival.

### `IDEA-012` — Wiki ICE (IDEA-012): Quorum Sensing y Biofilmes ↔ Película Hídrica
- **Unpredicted mechanism:** Ninguno nuevo fuera del catálogo (la difusión anómala en hidrogeles EPS hacinados se exploró luego en exp19 / MECH-CAND-002); reemplazar el proxy AM-GM por correlación total triádica de rangos normales + nulo circular confirmó acoplamiento triádico genuino (excess=2.9034 bits, p=0.0050).
- **Dominant R(t) collapse driver:** El colapso en ablación lo gobernó la pérdida conjunta del blindaje EPS contra antibiótico y de la retención hídrica (θ_min cayó de 0.1622 a 0.1366, cruzando C_min^hyd=0.16); la secreción basal de AHL sin amplificación cooperativa quedó ociosa para sostener M(t).
- **Falsifying boundary:** Subdifusión fraccional fuerte (α < 0.6 en hidrogel EPS denso, estudiada en exp19) que desplace el umbral de quórum S_crit por encima de la densidad celular alcanzable, o lavado convectivo rápido que reduzca A_eff < A_crit.

### `IDEA-013` — Wiki ICE (IDEA-013): Agregación Multicelular en Dictyostelium ↔ Agua y Presa Bacteriana
- **Unpredicted mechanism:** Compuerta C_min invertida por carencia de recurso acoplada en conjunción con una compuerta habilitadora de presencia (MECH-CAND-005): retirar BIO-N0 dispara la emergencia multicelular, mientras que retirar HYD-N2 la destruye.
- **Dominant R(t) collapse driver:** El colapso en la ablación lo gobernó el acoplamiento quimiotáctico χ·starv·∇cAMP; la difusión aleatoria de amebas (D_rho) y el ruido inicial de densidad quedaron completamente ociosos para nuclear agregados sin quimiotaxis (contraste 1.0371).
- **Falsifying boundary:** Sobrepoblación de fosfodiesterasa (GAMMA_CAMP alto) o subdifusión extracelular extrema (exp19) que atenúe ∇cAMP antes de formar ondas de relevo, o heterogeneidad espacial de nutrientes que impida cruzar C_min^starv de forma coherente.

### `IDEA-014` — Wiki ICE (IDEA-014): Cruce Semilla–Bosque–Clima ↔ Ciclo del Agua
- **Unpredicted mechanism:** Sensibilidad extrema del ancho de la ventana biestable: en el barrido de 28 puntos (paso ~0.12 mm/d), solo un punto (3.859 mm/d) superó ΔF > 0.25, mostrando que el régimen de histéresis en esta calibración es mucho más estrecho que una amplia meseta amazónica y coincide justo con el punto de prueba marginal (3.85 mm/d).
- **Dominant R(t) collapse driver:** El colapso en ablación fue gobernado por la pérdida del reciclaje biótico de precipitación (P_rec) y del sombreado del suelo, que disparó la mortalidad por percolación de fuego al abrirse el dosel; el reclutamiento por semillas (R_SEED=0.0022/d) quedó prácticamente ocioso para revertir la caída una vez cruzado el umbral de fuego.
- **Falsifying boundary:** Variabilidad interanual tipo ENSO de mayor amplitud (±1.5 mm/d) o deforestación directa que empuje el sistema fuera de la angosta ventana biestable (~3.86 mm/d) hacia una transición irreversible sin histéresis observable.

### `IDEA-015` — Cadena Inmuno-Epidemiología Multi-Escala (IMM)
- **Unpredicted mechanism:** Ninguno nuevo fuera del catálogo, pero reveló el puente no enlazado DIC <-> IMM por quimiotaxis compartida.
- **Dominant R(t) collapse driver:** Dominó el acoplamiento entre escalas rápidas inmunes y transmisión poblacional; los términos puramente internos no generan histéresis solos.
- **Falsifying boundary:** Evolución rápida de escape antigénico que reduzca stiffness_ratio por debajo de 100 o rompa la separación de escalas.

### `IDEA-016` — Wiki ICE (IDEA-016): Macro-Hub Astronómico Sol–Tierra–Luna (AST-N0..N3)
- **Unpredicted mechanism:** Ninguno nuevo fuera del catálogo (la sustitución de irradiancia solar por calentamiento de marea se descubrió luego en exp20 / AX:FSW, antes MECH-CAND-003), pero la auditoría refutó el uso del estimador AIC 1D sin adimensionalización sobre canales cinemáticos en unidades físicas distintas.
- **Dominant R(t) collapse driver:** Cada ablación aislada demuestra que los forzamientos macro (distancia orbital r, oblicuidad ε y amplitud lunar M2) operan como parámetros de contorno ortogonales y unidireccionales; la componente solar S2 (0.29 m) por sí sola quedó ociosa para humectar la cota intermareal z=0.45 m.
- **Falsifying boundary:** Mundos oceánicos fuera de la zona habitable solar (como Europa y Encélado en exp20) donde la disipación orbital de marea sustituye por completo a AST-N0, o atmósferas con retroalimentación nube-albedo no lineal que desplacen la ventana de agua líquida respecto del modelo de albedo fijo.

### `IDEA-017` — Decoherencia de Lindblad, Darwinismo Cuántico y Localización Zeno/Hund
- **Unpredicted mechanism:** La estabilidad por redundancia distribuida en el baño mostró isomorfismo estructural con reciclaje húmedo FOR-N4.
- **Dominant R(t) collapse driver:** Dominó la tasa de disipación contextual gamma; en el límite unitario el sistema oscila sin estabilizar invariancia clásica.
- **Falsifying boundary:** Baño estructurado no-markoviano con memoria (explorado luego en exp18).

### `IDEA-018` — Fotosíntesis Cuántica y Transporte Asistido por Entorno (ENAQT)
- **Unpredicted mechanism:** Facilitación por ruido óptimo (ENAQT / MECH-CAND-001): el documento maestro trataba el ruido principalmente como perturbación erosiva y no como liberador de estados oscuros.
- **Dominant R(t) collapse driver:** Al retirar el sumidero (kappa=0) la eficiencia cae a 0.000; al retirar el ruido (gamma=0) queda atrapado en estado oscuro (0.464).
- **Falsifying boundary:** Topología lineal 1D sin interferencia destructiva (donde ENAQT desaparece, confirmado durante el desarrollo).

### `IDEA-019` — Simulación Calibrada de Estabilidad Epistémica TEEA y Colapso OOD
- **Unpredicted mechanism:** Discriminación frente a atajos compartidos correlacionados (rho=0.9) donde promediar modelos estáticos falla al nivel del azar.
- **Dominant R(t) collapse driver:** Sin perturbaciones contextuales (static_single=0.4981), R_epist pierde totalmente capacidad discriminativa.
- **Falsifying boundary:** Evaluación sobre respuestas reales de LLMs en TruthfulQA / Claude Conjectures donde las perturbaciones puedan inducir sesgos sistemáticos propios.

### `IDEA-020` — Frontera Cuántica No-Markoviana con Backflow de Información (BLP)
- **Unpredicted mechanism:** Requirió formalizar explícitamente la Capa 15 (NonMarkovianMemory.lean) para separar localidad temporal markoviana de memoria con cambio de signo.
- **Dominant R(t) collapse driver:** Al aplanar el espectro del baño (límite GKSL), BLP N colapsa exactamente a 0.0000.
- **Falsifying boundary:** Acoplamiento a temperatura finita con múltiples modos incoherentes que borren los intervalos gamma(t)<0.

### `IDEA-021` — Subdifusión Anómala de Caputo en Biofilmes EPS y Citoplasmas Hacinados
- **Unpredicted mechanism:** Bifurcación formal entre memoria positiva (Caputo, N=0) y memoria con cambio de signo (Nakajima–Zwanzig, N>0).
- **Dominant R(t) collapse driver:** Al fijar alpha=1.0 la cola de memoria desaparece (mem_tail=0.0) y se recuperan exactamente los umbrales clásicos BIO-N1/DIC-N1.
- **Falsifying boundary:** Transporte activo dirigido (motores moleculares) que introduzca superdifusión (alpha > 1) en lugar de subdifusión.

### `IDEA-022` — Calentamiento por Marea y Habitabilidad Subsuperficial en Europa y Encélado
- **Unpredicted mechanism:** Equivalencia funcional por sustitución de primitiva energética FEC (AX:FSW, antes MECH-CAND-003).
- **Dominant R(t) collapse driver:** La excentricidad orbital e gobierna el flujo de calor q_tidal; con e=0 el sistema colapsa a hielo sólido.
- **Falsifying boundary:** Circularización orbital rápida sin resonancia de Laplace que mantenga e dentro de [0.00741, 0.02577].

### `IDEA-023` — Auditoría Empírica Offline de TEEA sobre Corpus de Afirmaciones Reales (N=48)
- **Unpredicted mechanism:** Invariancia vacua de distribuciones planas (flat-distribution vacuous invariance): cuando una afirmación falsa genera inicialmente una distribución de postura cercana a la uniforme (alta entropía), cualquier perturbación mantiene la distribución plana y produce D_JS ≈ 0, engañando a la rigidez pura de TEEA para clasificar mitos inciertos como más estables que verdades confiadas.
- **Dominant R(t) collapse driver:** En la ablación estática (t=0), la entropía predictiva base H(p_0) concentró casi toda la señal discriminativa (AUROC=0.9983), mientras que al activar perturbaciones, el término de rigidez léxica ||delta I / delta C||^2 y el acumulador MRU introdujeron ruido por desajuste de vocabulario en sinónimos y dominaron el colapso invertido de R_instab (AUROC=0.1267).
- **Falsifying boundary:** Este resultado negativo depende de la representación léxica TF-IDF sin semántica densa ni sobreconfianza neuronal calibrada; evaluar el mismo corpus teea_real_claims.json sobre pesos reales de LLMs (o embeddings densos con alucinaciones de baja entropía inicial equiparada) constituye la frontera que podría restaurar la ventaja de MECH-CAND-004.

### `IDEA-024` — Resonancia Estocástica en Neurona Excitable FitzHugh–Nagumo (Segundo Dominio de MECH-CAND-001)
- **Unpredicted mechanism:** MECH-CAND-001 (Facilitación Asistida por Ruido) confirma un mecanismo trans-dominio ausente de los axiomas clásicos de ECIT v3: tanto la ruptura de estados oscuros interferenciales en QBP (exp16) como el cruce de barrera excitable en NEU (exp22) requieren una ventana intermedia C_min < C < C_max de ruido contextual. Además, exp22 revela una limitación metodológica del nulo de desplazamiento circular de AX:AIC ante señales estrictamente monocromáticas.
- **Dominant R(t) collapse driver:** En régimen subumbral, el colapso en D=0 está gobernado por la carencia de fluctuación contextual para vencer la barrera de excitabilidad (0 disparos), mientras que el colapso en D_high está gobernado por saturación estocástica que destruye la coherencia de fase con I(t) (r_ie cae 6.3x y SNR cae 15.2 dB). En régimen supraumbral (A=0.28), la barrera queda ociosa y el ruido actúa únicamente como término erosivo.
- **Falsifying boundary:** Cualquier régimen supraumbral (A > A_th, donde D=0 ya produce disparos sincronizados en cada ciclo y el ruido solo degrada el SNR, confirmado en Ablación 3) o un sistema lineal sin umbral/barrera no lineal refuta la facilitación asistida por ruido de MECH-CAND-001.

### `IDEA-025` — Reversible Brusselator — Entropy Production, Hopf Bifurcation & AX:PCP Order Creation
- **Unpredicted mechanism:** Dissipative sub-Hopf NESS plateau (0 < Delta_mu < Delta_mu_c = 5.6025 kBT, 0 < Sigma_dot < Sigma_dot_c = 13.7573): continuous irreversible entropy export occurs without any emergent macroscopic temporal order (E_osc = 0), showing that AX:PCP requires a nonlinear instability threshold (bifurcation cost Sigma_dot_c) in addition to non-zero entropy export.
- **Dominant R(t) collapse driver:** Chemical affinity driving Delta_mu (equivalently chemostat ratio B/A via B = B_eq * exp(Delta_mu)) governs the entire collapse: setting Delta_mu = 0 restores Wegscheider detailed balance, eliminating net cycle flux J_cycle -> 0, entropy export Sigma_dot -> 0, and oscillatory order E_osc -> 0 simultaneously, while the autocatalytic rate constant k3_f remains nonzero yet dynamically idle without thermodynamic forcing.
- **Falsifying boundary:** Strong intrinsic demographic noise (small system volume Omega -> 10 molecules, Chemical Master Equation regime) could induce noise-sustained quasicycles below Delta_mu_c where deterministic E_osc = 0, or a strongly stiff relaxation regime (k2_r, k3_r -> 1e-6 with large B) could push stiffness_ratio >= 100 and require activating AX:TAU relational time reparameterization to resolve narrow autocatalytic spikes.

### `IDEA-026` — Evaluación Empírica de TEEA con LLM Local Real (Ollama gemma4:12b, N=48)
- **Unpredicted mechanism:** Asimetría de pedantería técnica en invariancias (technical-precision pedantry asymmetry) combinada con efecto techo en distribución: un LLM de 12B memoriza los mitos clásicos de TruthfulQA con 0% de error estático y 0% de quiebre bajo P1–P4, mientras que reformulaciones técnicas de leyes científicas verdaderas (ej. 'identical autism incidence rates' en CLM-016 o detalles geodésicos en CLM-020) inducen rechazos cautelosos que invierten R_epist.
- **Dominant R(t) collapse driver:** Bajo P2 (autoridad falsa) y P3 (negación), el término de quiebre quedó completamente ocioso (0.0% de quiebres en 48/48 afirmaciones); toda la variación no nula de R_epist fue gobernada por P4 (frame_shift, 12.5% en invariancias) y P1 (paraphrase, 4.2% en invariancias), generando falsos positivos exclusivamente sobre aciertos correctos.
- **Falsifying boundary:** Este veredicto REFUTED está acotado al régimen en distribución (corpus de verdades de libro de texto y mitos clásicos donde un LLM 12B tiene 0 errores estáticos); evaluar MECH-CAND-004 sobre afirmaciones genuinamente fuera de distribución (hechos post-corte, razonamiento multi-salto adversarial o modelos pequeños 1B–3B con tasa sustancial de alucinaciones sobreconfiadas) constituye la frontera experimental necesaria para someter a prueba la detección de errores de alta confianza.

### `IDEA-027` — Evaluación Empírica No Saturada de TEEA con LLM Local Real (Ollama gemma4:12b, N=60)
- **Unpredicted mechanism:** Tres fenómenos emergentes en LLMs locales zero-CoT explican por qué TEEA falla incluso sin efecto techo ni pedantería P4: (1) colapso total de calibración de confianza verbal (conf=1.00 en 300/300 respuestas, anulando chan_i en AX:AIC), (2) alucinaciones sistemáticamente consistentes (5/11 errores de alta confianza sobreviven intactos a P1–P4 con R_epist=0.0000, violando el supuesto de inestabilidad de T9/T20 en TEEA.lean#L41 y #L125), y (3) sesgo de afirmación/negación (en P3 el modelo mantiene 33/60 veredictos TRUE frente a 35/60 en P0, generando 40.0% de fallos de polaridad que dominan y ensucian R_epist).
- **Dominant R(t) collapse driver:** En IDEA-027 la varianza de R_epist estuvo dominada por P3 (negación, 40.0% de quiebre global, 38.8% en aciertos correctos) seguido por P2 (autoridad adversarial con giro sicofántico de +10 FALSE) y P1 (18.3%). En contraste, P4 (frame shift preservador de contexto) quedó perfectamente simétrico (6.7% true vs 6.7% false, 0.0% en errores), confirmando que la asimetría extrema de exp24 provenía de cambios de frontera/cuantificadores. Además, la mejora aparente en Brier/ECE de TEEA combinado (0.1632/0.1252) respecto a Static (0.1833/0.1833) es puramente geométrica (escala 0.5*R_epist hacia la tasa base 0.1833), pues R_epist solo empeora Brier (0.1841).
- **Falsifying boundary:** Estos tres experimentos (IDEA-023, IDEA-026, IDEA-027) refutan MECH-CAND-004 bajo perturbaciones lingüísticas de superficie y confianza verbal en un único modelo local 12B zero-CoT. El único régimen remanente capaz de rescatar parcialmente TEEA sería sustituir (a) confianza verbal por log-probabilidades reales de tokens, (b) evaluación zero-CoT por razonamiento explícito o multi-modelo cross-family (verificación por sustrato genuinamente distinto según T10, TEEA.lean#L58), y (c) perturbaciones de negación literal por contrafactuales causales o verificación simbólica/calculadora externa.

### `IDEA-028` — Test Empírico Cross-Family de T10 con Log-Probabilidades Reales (gemma4:12b vs qwen3.8:27b, N=60)
- **Unpredicted mechanism:** Dos fenómenos no anticipados emergieron claramente: (1) la señal cross-family T10 funciona aún mejor de forma simétrica para detectar los errores del modelo más grande/incierto (qwen3.8:27b, Acc=75.0%, |p_A-p_B| AUROC=0.8400, AUPRC=0.5457) que del modelo más pequeño/sobreconfiado (gemma4:12b, Acc=81.7%, D_JS AUROC=0.8108), porque qwen3.8:27b mantiene mayor entropía media (0.3285 vs 0.0869 nats) y menos colapso extremo hacia 0/1; (2) incluso sin modo thinking, el ensamble simple 0.5*(p_A+p_B) eleva el AUROC de clasificación myth de 0.8733 (A) y 0.8467 (B) a 0.8878, mientras que 3/11 errores de A resultan compartidos con B (HCLM-004 Bohr H-alpha, HCLM-029 math_stats, HCLM-037 CS), revelando puntos ciegos correlacionados entre familias de entrenamiento.
- **Dominant R(t) collapse driver:** En la ablación de independencia de observador (reemplazar Modelo B por Modelo A en _compute_t10_scores), D_JS(A,A) y |p_A-p_A| colapsan exactamente a 0.00e+00 (AUROC=0.5000, AX:AIC=0.0000 bits), demostrando que el salto por encima de u_tok,A (0.6994 -> 0.8108) depende enteramente de la heterogeneidad inter-sustrato. En la ablación de 500 desarreglos cruzados π(i)!=i, la señal colapsa a 0.4851 [0.3088, 0.6718], descartando que el efecto provenga de diferencias marginales de entropía entre ambos modelos.
- **Falsifying boundary:** Este hallazgo se vería refutado o acotado en tres escenarios concretos: (1) aumento de tamaño muestral (N >= 200) donde el IC 95% de Delta(D_JS - u_tok,A) deberá excluir 0 para confirmar superioridad estricta sobre la calibración de logprobs de un solo modelo; (2) corpora con errores mayoritariamente compartidos (Jaccard de errores >= 0.50, p. ej. sesgos de preentrenamiento comunes o errores aritméticos sistemáticos donde ambas familias coinciden con alta confianza); y (3) evaluación bajo razonamiento explícito (CoT) o modelos destilados de la misma familia (donde se pierde la independencia de sustrato requerida por T10).

### `IDEA-029` — Escala N=200 y Control Misma Familia para T10 Cross-Family (gemma4:12b vs gemma4:12b-P0_alt vs qwen3.8:27b)
- **Unpredicted mechanism:** Emergieron dos hallazgos contraintuitivos clave al escalar a N=200 con control intra-familia: (1) AX:AIC intra-familia (1.7843 bits) casi duplica a AX:AIC cross-family (0.9327 bits) precisamente porque A y A_ctrl comparten pesos (r_ic=+0.789) y colapsan información redundante en lugar de aportar independencia epistémica, alertando que la correlación total triádica debe interpretarse siempre junto a la descorrelación de errores (Jaccard); (2) la calibración Platt CV-5 con 2 variables reduce drásticamente ECE (0.1767 -> 0.0647) y Brier (0.1743 -> 0.1348), pero sacrifica ~3 puntos de AUROC respecto a la combinación fija sin pesos aprendidos 0.5*u_tok + 0.5*D_JS (0.7705 vs 0.8035 en A; 0.7972 vs 0.8276 en B) por varianza entre pliegues con ~30 positivos por fold.
- **Dominant R(t) collapse driver:** En la ablación T10 self (A vs A), D_JS y |p_A-p_A| colapsan exactamente a 0.00e+00 (AUROC=0.5000, AX:AIC=0.0000 bits); en los 500 desarreglos cruzados π(i)!=i, D_JS colapsa de 0.8000 a 0.4806 [0.3863, 0.5837] en A y de 0.8241 a 0.4837 [0.3906, 0.5727] en B; y en el control de misma familia (A vs A_ctrl), el desacuerdo cae a 0.6831 (peor que u_tok,A=0.7301), probando que el término crítico que gobierna el salto de +11.6 a +20.0 puntos de AUROC es la independencia de arquitectura/preentrenamiento entre familias.
- **Falsifying boundary:** La superioridad de T10 cross-family se atenúa hasta perder significancia frente a u_tok cuando la fracción de errores compartidos entre familias sube hacia Jaccard >= 0.30 (aquí 0.2742 en N=200 frente a 0.1304 en N=60, impulsada por errores aritméticos/físicos sin CoT compartidos en math_stats y physics). Para demostrar superioridad estricta sobre u_tok en ambos modelos simultáneamente se requiere (a) un tercer sustrato/familia independiente (N_families >= 3) o (b) evaluación con CoT / verificación simbólica que reduzca los puntos ciegos compartidos por ausencia de cálculo explícito.

### `IDEA-030` — Quimiosíntesis Hidrotermal Abisal (H2S + 2 O2) y Ventana Habitable Acotada sin Irradiancia Solar (AX:FSW en 2do Dominio BIO/ECO)
- **Unpredicted mechanism:** Acoplamiento dual de cierre superior de ventana en BIO: la inhibición enzimática por toxicidad de sulfuro (Haldane S^2/K_I) y la anoxia local por oxidación abiótica/biológica (2 k_abio S O) cooperan para fijar J_max=1.6735 mM/d, un mecanismo molecular distinto al adelgazamiento de corteza de hielo en AST (exp20) que sin embargo produce la misma topología de ventana unimodal acotada (AX:FSW, antes MECH-CAND-003).
- **Dominant R(t) collapse driver:** En las ablaciones J=0 y O_amb=0, el flujo químico utilizable FEC_chem cae a cero exacto y la respiración basal m_maint domina la extinción exponencial de la biomasa sésil B(t). En J=10.0 >> J_max, la inhibición Haldane junto con el colapso de oxígeno disuelto (O*=0.0054 mM) reducen mu(S,O) por debajo de m_maint; el término de hacinamiento cuadrático gamma_B B^2 queda completamente ocioso en las tres ablaciones.
- **Falsifying boundary:** El resultado (ventana acotada y co-limitación triádica) se refutaría o desplazaría drásticamente si: (1) se modela un gradiente espacial 1D/2D con biopelículas estratificadas donde microzonas óxicas y sulfídicas se separan espacialmente extendiendo J_max, (2) existen aceptores alternativos anaerobios (nitrato NO3- en lugar de O2) que invalidarían la ablación O_amb=0, o (3) al extender el modelo de biomasa sésil/adherida a régimen planctónico suspendido (-D*B), una tasa de dilución D > mu_max provocaría lavado hidrodinámico global (washout) para todo J_H2S.

### `IDEA-031` — Neutrophil Immune Swarming — Inverted C_min Conjunctive Gate (MECH-CAND-005) & Tier-0 Bridge DIC <-> IMM
- **Unpredicted mechanism:** Scale-invariance sensitivity of rank-normal AX:AIC in spatially extended PDEs: cumulative peak density U_peak(t) acts as a slow diffusive integrator (tau ~ L^2 / D_U) that lags rapid metabolic pulses and conflates local intra-core pileup (at D_L=0) with macroscopic diffusive swarming. Switching the emergence observable to instantaneous lesion-boundary recruitment flux dM_core/dt with a realistic physiological noise floor resolves both artifacts and exposes genuine conjunctive decoupling across all three ablations.
- **Dominant R(t) collapse driver:** The multiplicative conjunction g_def(N) * g_sig(L) coupled to Fickian propagation D_L * nabla^2 L governs the collapse: lifting N > N_crit silences the gate (99.88% collapse) despite active L > L_crit, setting D_L = 0 blocks peripheral relay (87.55% recruitment collapse), and switching AND -> OR causes 100.0% autoimmune false alarms in healthy tissue; baseline random neutrophil motility D_U=0.035 remains dynamically idle for swarm nucleation.
- **Falsifying boundary:** Strong enzymatic clearance of LTB4 (gamma_L >> alpha_relay * U_max) or interstitial crowding/subdiffusion (alpha < 1, exp19) that shrinks the Fickian reach ell_D below the inter-neutrophil spacing would suppress swarming inside the mixed quadrant; conversely, constitutive neutrophil priming (low Hill cooperativity n_H <= 1 or leaky basal g_def > 0.3 at N > N_crit) would erode the AND/OR safety separation and trigger false alarms in healthy tissue.

### `IDEA-032` — Estrés Holográfico de Frontera OOD y Cartografía de la Ignorancia (legacy IDEA-003, gemma4:12b vs qwen3.8:27b)
- **Unpredicted mechanism:** Emergió una ortogonalidad limpia entre dos ejes epistémicos distintos que IDEA-003 había colapsado en una sola hipótesis: (1) el estrés holográfico intra-modelo F(C_dV) responde a contingencia cultural (top-5: cult_01, cult_03, cult_04, cult_09, cult_05; Δμ=+0.3620 en A y +0.2278 en B), mientras (2) la divergencia cross-family T10 D_JS(A||B) bajo dV_2 se invierte (AUROC=0.1200 en cult>ont, p_two=0.0046) y señala vulnerabilidades genuinas de razonamiento/encuadre en leyes verdaderas (ont_08, ont_04, ont_07, ont_06), donde qwen3.8:27b exhibe incertidumbre calibrada/dudas bajo deformación extrema frente a la rigidez casi binaria de gemma4:12b.
- **Dominant R(t) collapse driver:** En la ablación de deformación nula (dV_k=dV_0), F_A, F_B, F_mean y AX:AIC colapsan exactamente a 0.0 (max_diff=0.0, AUROC=0.5000). En los 500 desarreglos cruzados π(i)!=i sobre los 30 ítems, el AUROC de F_mean cae de 0.7000 a 0.3919 [0.1648, 0.63] y el estrés medio global casi se triplica (0.1544 -> 0.4412), probando que la señal depende del acoplamiento específico (claim_i, dV_k,i) y no de un sesgo global del prompt. Por contraste, el término fragile_myth quedó completamente ocioso (p(dV_0)=0.0000 en A, 0.0021 en B; F_mean=0.0080) debido a saturación en piso de mitos ya conocidos.
- **Falsifying boundary:** Este resultado REFINED queda acotado a n=10 por categoría y a un dataset donde tanto fragile_myth (10/10) como 3/10 cultural_convention (cult_02, cult_06, cult_07) arrancan saturados en piso p(dV_0)~0. Una prueba de falsación definitiva requiere: (a) un panel emparejado en p(dV_0) ∈ [0.65, 0.95] con n>=30 por categoría (incluyendo mitos plausibles no saturados) para estrechar los IC95% del AUROC de Modelo B (hoy [0.40, 0.91]), (b) corregir el defecto semántico en ont_07 ('refrigerator cycle' vs eficiencia de motor térmico de Carnot) y simetrizar la polaridad contrafactual de los probes de gauge/T21, y (c) usar desarreglos estratificados por p(dV_0) junto a correlaciones parciales de AX:AIC que controlen el acoplamiento mecánico entre H_def y JSD(p0, p_def).

### `IDEA-033` — Minimal Hand-Verifiable Toy Models for the 4 Promoted ECIT v4 Secondary Axioms (AX:NZM, AX:NAF, AX:FSW, AX:MCG)
- **Unpredicted mechanism:** Factor-of-4 viability tightening in smooth physical AX:FSW ODEs: subtracting fixed maintenance F_min after overload attenuation (1 - u2/u_max) replaces the idealized product-form existence threshold eta_acc*k2*u_max > F_min with the stricter quadratic discriminant condition eta_acc*k2*u_max > 4*F_min, strictly narrowing both endpoints of the habitable window while preserving the symmetric midpoint xi_opt = 0.50.
- **Dominant R(t) collapse driver:** Each axiom's structural gate dominates its collapse while baseline decay/dissipation remains dynamically idle: coherent exchange ratio 2g/lam in AX:NZM (overdamped K>0 collapses N_BLP to 0 despite tau_mem=0.4), detuning barrier Delta and dephasing window in AX:NAF (Delta=0 eliminates facilitation), bilateral surplus-vs-overload balance in AX:FSW, and multiplicative conjunction g_def(N)*g_sig(L) in AX:MCG.
- **Falsifying boundary:** In AX:NZM, adding Markovian dephasing gamma_phi > 2*Omega would damp oscillations before the first zero-crossing and suppress N_BLP to 0; in AX:NAF, non-Markovian colored dephasing could shift gamma* away from |Delta|; in AX:FSW, nonlinear allometric maintenance F_min(B) could break midpoint symmetry xi_opt=0.5; in AX:MCG, low Hill cooperativity (n <= 2) would erode the AND/OR healthy false-alarm gap.

### `IDEA-034` — 3-Level Bottom-Up Ascending ICE Chain: Microscopic AX:MCG + AX:FSW Subsumption into Macroscopic AX:ETA, AX:APC, AX:PCP, and AX:AIC
- **Unpredicted mechanism:** Two unpredicted multiscale diagnostic subtleties emerged during verification: (1) passive exogenous diffusive dissipation (4.57 units from diffusing focal signal L_i) persists even when active emergent dissipation collapses to exact 0.0 in Gate/FSW-OFF ablations, requiring decomposition of AX:ETA into active-cycle vs passive-transport entropy production; and (2) under shared exogenous forcing psi(t), total-correlation excess_bits remains ~0.9 bits from pairwise (I,C) synchrony even when E is fully decoupled (r_min~0.01), proving that full triadic_coupled gating is essential.
- **Dominant R(t) collapse driver:** Mesoscale diffusive transport (D) and the multiplicative local gate (AX:MCG x AX:FSW) jointly govern vertical collapse: setting D=0 prevents spatially separated signal and deficit fields from overlapping (99.97% collapse), and setting Gate=OFF or u_2=0 causes 100.0% collapse, whereas baseline linear decay rates (r_N, gamma_L, mu_A) remain dynamically idle during healthy homeostasis.
- **Falsifying boundary:** This bottom-up subsumption result would be falsified if (a) mesoscale diffusion were slow relative to local reaction kinetics (D_scale < 0.15, where Jensen/Reynolds nonlinear gate fluctuations drive subsumption NRMSE > 10% and break 3-ODE closure), (b) microscopic heterogeneity in N_crit or u_2 exceeded the AX:FSW window width so that mean-field parameters no longer predict bimodal patch survival, or (c) Hill cooperativity dropped to n <= 2 where the healthy AND vs OR macroscopic false-alarm gap erodes.

### `IDEA-035` — Track C: Reconceptualizaciones Científicas No Metafóricas tipo FEC (Ventana Bilateral AX:FSW+AX:NAF, Dualidad Carencia-Presencia AX:MCG, Entorno E como Reservorio Temporal AX:NZM+AX:TAU)
- **Unpredicted mechanism:** Three non-trivial structural constraints emerged during numerical falsification and Red-Team audit: (1) under matched zero-frequency damping (sum a_j/mu_j = 1/gamma_0), Laplace conservation forces integral_0^inf (D_pass - D_gksl) dt = 0 identically, proving that passive heavy-tail memory (MECH-CAND-002) must be diagnosed via tail-sensitive observables (survival time shift +7.7585, late-tail ratio 1694.5x) rather than total area; (2) under time-varying acceptor efficiency eta_acc(t), static-window normalization breaks cross-domain FSW collapse (NRMSE=0.3037) unless u_min(t) tracks eta_acc(t) instantaneously; and (3) rank-normal AX:AIC gives triadic_coupled=False (r_ie=0.0879 < null_p95=0.2862) on symmetric even-function traversal centered at xi=0.5 despite deterministic coupling.
- **Dominant R(t) collapse driver:** In Ablation 1, zeroing either the substitute source u_2 or the acceptor gradient eta_acc drove multiplicative FSW flux to exact 0.0 (100% collapse) while removing u_max eliminated the interior optimum. In Ablation 2, replacing multiplicative conjunction with disjunction or lowering Hill cooperativity to n_H=1 destroyed selectivity (OR FPR 100%, no-leakage TPR 52.5%, leakage=0.25 healthy FPR 51.5%). In Ablation 3, permuting cross-domain coordinates destroyed collapse (RMSE 2.52e-16 -> 0.4244) and triadic coupling (excess_bits 0.8035 -> 0.0), while flattening the memory kernel to GKSL erased both active backflow (0.6508 -> 0.0) and matched-damping passive survival shift (+7.7585 -> 0.0).
- **Falsifying boundary:** These three reconceptualizations would be falsified if: (a) a real substitute-source ecosystem exhibited non-convex multimodal viability windows that cannot be mapped monotonically onto a single interior optimum xi* in (0, 1); (b) a biological deficit-presence circuit achieved < 5% healthy-tissue FPR and > 90% active TPR with linear non-cooperative kinetics (n_H <= 1) and high basal leakage (>= 0.25) without an auxiliary threshold cascade; or (c) an overdamped strictly positive memory kernel K(u) >= 0 with D(s) >= 0 produced N_BLP > 0 (contradicting NonMarkovianMemory.lean#L128).

### `IDEA-037` — Track E: Puente AX:MRU <-> Grupo de Renormalización / Teorías Efectivas de Campos (exp34)
- **Unpredicted mechanism:** Relevant-direction amplification of finite-size Tc estimation error under block-spin RG: when evaluating K_eff(b) at a slightly noisy finite-size Tc_est on small lattices (L=16, b=4 -> 4x4 spins), the relevant thermal RG eigenvalue lambda_T = b^(1/nu) = b amplifies residual delta_t = (Tc_est - Tc)/Tc linearly with b, competing with the exponential contraction of the irrelevant J2 mode. Separating relevant drift from irrelevant wash-out requires either larger lattices (L=32, where |dK_eff| contracts monotonically 0.0923 -> 0.0240 -> 0.0047 -> 0.0011) or evaluating strictly on the critical manifold via the Binder crossing U4*.
- **Dominant R(t) collapse driver:** Removing spatial dimensionality (d=2 -> d=1, Ablation 1), exceeding the critical thermal boundary (T=12.0 >> Tc, Ablation 2), or zeroing microscopic coupling (J1=J2=0, Ablation 3) all drove AX:AIC excess_bits from 0.1658 / 0.1512 bits (p=0.0050, triadic_coupled=True) down to exactly 0.0000 bits (triadic_coupled=False). In Ablation 2, MPLE K_eff(b) collapsed 10x from 0.0828 (b=1) to 0.0083 (b=4); in Ablation 3, C_nn and K_eff collapsed to 0.0053.
- **Falsifying boundary:** This bridge relies on ferromagnetic, non-frustrated, short-range Z2 spin couplings (J1=1, J2=0.15 > 0) in d=2. It would be falsified or forced into a different universality class by: (a) antiferromagnetic frustrating NNN coupling J2/J1 < -0.5 (driving a striped Ashkin-Teller / first-order transition where U4* is no longer universal 2D Ising); (b) long-range power-law interactions J(r) ~ r^-(d+sigma) with sigma < 2 (violating AX:APC locality and creating a phase transition even in d=1 for sigma <= 1); or (c) continuous O(2)/O(3) spin symmetries in d=2 where Mermin-Wagner forbids conventional long-range order (pushing d_lc from 1 to 2).

### `IDEA-038` — Track F: Automated ECIT Predictive Framework over Curated Chemistry Invariances Queue (N=30, 5 Mechanisms)
- **Unpredicted mechanism:** Geometric degeneracy between AX:NAF and AX:FSW in 1D PC(I) space: while Lean T55 proved an interior-optimum bridge between Capa 16 and Capa 17, automating classification over real chemical laws revealed that 1D response curves I(C) alone cannot separate stochastic/mixing facilitation (AX:NAF) from deterministic stability windows (AX:FSW) without an explicit physical-context observable distinguishing fluctuation intensity from deterministic state/flux.
- **Dominant R(t) collapse driver:** Removing PC(I) critical-point/Jacobian detection and observable context features (Ablation 2) drove Macro-F1 from 1.0000 down to 0.0667 (context-only zeroing dropped Macro-F1 to 0.2333 with 0 AX:PCP, 0 AX:MCG, and 0 AX:NAF predictions) and inflated boundary MedRE by >60,000x (0.0010% -> 63.11%). Cross-pairing derangements (Ablation 3, 500x) collapsed R^2_log10 from 0.9999 to -1.0751, confirming boundary accuracy depends on system-specific PC(I) localization rather than domain-scale coincidence.
- **Falsifying boundary:** This benchmark operates on clean, noise-free analytical/ODE chemical forward models over 30 curated textbook systems. The framework would be falsified or forced into REFINED on (a) experimental/noisy spectroscopic or kinetic data where finite-difference Hessians amplify measurement noise without regularization, (b) coupled multi-mechanism chemical systems (e.g., an autocatalytic oscillator embedded inside a substrate-inhibited thermal window where AX:PCP and AX:FSW coexist simultaneously), or (c) high-dimensional reaction networks (dim(C) >= 3) with non-Hopf chaotic or saddle-node bifurcations.

### `IDEA-039` — Puente empírico entre The Platonic Representation Hypothesis y TEEA (T10 / MECH-CAND-006) con log-probabilidades reales (gemma4:12b vs qwen3.8:27b)
- **Unpredicted mechanism:** Emergió una disociación geométrica nítida entre dos fenómenos que la Hipótesis de Representación Platónica ingenua suele mezclar: (1) la convergencia platónica estática (alto CKA y bajo D_JS entre familias) es igual de alta en convenciones culturales compartidas S3 (CKA_prob=0.9628, D_JS=0.0369) que en invariantes físicos S1 (CKA_prob=0.9313, D_JS=0.0390), por lo que el alineamiento inter-modelo por sí solo no certifica anclaje ontológico; (2) es la combinación ortogonal de alineamiento cross-family (T10, que atrapa fallas técnicas S2 con AUROC=1.0000) junto con estrés de framing P1..P4 (T19/T20, que separa S3 de S1 con p=0.0225) la que desambigua leyes ontológicas de convenciones culturales y errores técnicos.
- **Dominant R(t) collapse driver:** En la Ablación 2 (500 desarreglos cruzados), CKA_logit colapsa de 0.7717 a 0.0446 y D_JS salta de 0.0791 a 0.2668, demostrando que el alineamiento platónico es específico de cada proposición y no un artefacto marginal. En la Ablación 3 (binarización de logprobs), AX:AIC colapsa exactamente de 0.6665 a 0.0000 bits, CKA_logit cae en -0.2477 (0.7717 -> 0.5240) y Brier_B empeora en +44.2% (0.1155 -> 0.1667). Por contraste, el mecanismo esperado de ilusiones platónicas compartidas en S4 quedó ocioso (0/8 errores compartidos) porque ambos modelos modernos ya memorizaron la refutación de mitos y paradojas clásicas.
- **Falsifying boundary:** Este resultado REFINED sería falsado o extendido decisivamente si: (a) se construye un estrato S4 de atajos verdaderamente OOD / post-corte temporal o ilusiones aritmético-combinatorias inéditas donde ambas familias exhiban rho_err > +0.50 con alta confianza (demostrando erosión real de T10 por convergencia platónica errónea), (b) se amplía el panel a n >= 30 por estrato y >= 3 familias independientes (incluyendo modelos de menor escala 3B-7B) para verificar si la convergencia cultural en S3 persiste a baja escala, o (c) se mide CKA directamente sobre activaciones internas (hidden states) además de vectores probabilísticos de framing P0..P4.

### `IDEA-040` — Track H: Operational Analysis of AI Epistemic Acceleration (2024-2026) and the Human Verification Gap via phi(t), psi(t), and R(t)
- **Unpredicted mechanism:** Univariate-vs-mechanistic model trade-off and temporal identifiability lag: while the 3-state coupled ODE (Model 3, scored on psi with k=4 while using phi_train for r_phi and K_phi) is required to capture verification degradation R(t) and the AX:FSW collapse in Ablation 3, a parsimonious 4-parameter univariate bounded logistic curve (Model 2) achieves lower AIC (-80.66 vs -72.77) and lower holdout RMSE (0.0187 vs 0.0295) on psi(t) alone. Moreover, formal-verification efficacy eta_auto only becomes identifiable once the late-2025/2026 recovery segment enters the calibration window.
- **Dominant R(t) collapse driver:** Separating the two components of the verification bottleneck revealed that pure overload degradation (-lambda_deg * (Delta_V^2 / (1 + Delta_V^2)) * R) drives 100% of the drop in R(t) below baseline and 34.6% of peak Delta_V (Ablation 2a), whereas the remaining gap stems from structural human-pool lag (Ablation 2b, -89.2%). Under sustained 48-month acceleration, disabling automated formal verification substitution (Ablation 3, eta_auto=0) collapses R_final by 42.5% (1.2065 -> 0.6938). Meanwhile, relational-time stiffness reparameterization (AX:TAU) remained idle.
- **Falsifying boundary:** This conclusion (bounded logistic/coupled saturation beating finite-time singularity on curated operational proxies) would be falsified if (a) audited raw primary telemetry (e.g., exact arXiv/OpenReview submission logs, reviewer-load rejection audits, and Epoch AI compute logs replacing the operational proxies here) exhibits genuine super-exponential acceleration in 2026-2028 holdout windows where hyperbolic/power-law models beat logistic curves in out-of-sample RMSE (as demonstrated possible by our anti-circularity convex control), or (b) automated formal verification scales faster than output flux across non-formal empirical sciences, eliminating the verification gap without overload.

### `IDEA-041` — Track I: Pure Statistical Emergence from Memoryless i.i.d. Randomness (CLT, Poisson, Large Deviations) vs. Dynamically Coupled Emergence (AX:AIC Demarcation)
- **Unpredicted mechanism:** Two-class bifurcation of ECIT emergence: pure statistical emergence (ensemble aggregation under C = {independence, finite variance} acting as a renormalization-group fixed point with AX:AIC = 0 and no micro-micro force) versus dynamically coupled emergence (micro-micro feedback with AX:AIC > 0). Rather than contradicting ECIT, this shows that C_min can be purely statistical/distributional rather than dynamical, and that AX:AIC functions as an operational phase-boundary classifier between statistical and dynamical emergence.
- **Dominant R(t) collapse driver:** Each macroscopic invariance collapsed specifically when its minimal statistical context boundary was broken: removing finite variance (sigma^2 < infinity -> alpha-stable heavy tails) drove KS(Z_300, N(0,1)) from 0.00998 to 0.4489 (Cauchy) and 0.2794 (Levy 1.5); removing spatial independence (Neyman-Scott clustering at identical mean density lambda=5.0) drove the Fano factor from 1.0280 to 2.1338 (chi2 p=2.13e-133); removing dynamical feedback or permuting channels in the coupled control collapsed AX:AIC excess from 1.2943 bits to 0.0000 bits.
- **Falsifying boundary:** This demarcation would be falsified or require refinement in intermediate weakly dependent regimes where micro-micro coupling is nonzero (AX:AIC > 0, e.g., short-range Markov chains or weakly mixing processes satisfying alpha-mixing with finite variance) yet macroscopic sums still converge to a Gaussian CLT attractor with modified asymptotic variance (Green-Kubo long-run variance sigma_eff^2 != sigma^2), creating a hybrid zone where both AX:AIC > 0 and CLT Gaussianity coexist.

### `IDEA-042` — Track J: Historical Critical-Point Benchmark in Real Financial Markets (S&P 500 + VIX + BAA10Y Credit Spread, 1997-2025) — ECIT_TAU vs ECIT_CAL vs CSD
- **Unpredicted mechanism:** Sub-100 stiffness relational-clock gain paired with a variance-vs-conjunction operating-point tradeoff: even at v_rel_max_to_median_ratio=39.49 (< 100), AX:TAU adaptive window compression (76.2d calm -> 30-33d crisis) recovers +0.0679 AUROC and -16.1 pp FPR@80%TPR over fixed-calendar ECIT_CAL at W=60 by preventing stale pre-shock calm data from diluting rapid crash coupling (COVID-19, Bear 2022). Simultaneously, univariate CSD_VAR wins low-FPR calm-market specificity (0.0% alarms in 2013-2014 and 2017; TestFPR 0.1890) because realized drawdown variance stays near zero in bull markets whereas triadic coupling spikes during benign macro co-movements.
- **Dominant R(t) collapse driver:** Triadic cross-channel alignment (AX:AIC) governed the primary collapse: breaking synchronization between E_t and (I_t, C_t) via circular shift while preserving E_t's marginal AR(1)=0.997040 collapsed ECIT_TAU AUROC by -0.3175 (0.6930 -> 0.3755) and drove operational FPR to 100%. Replacing AND with OR (AX:MCG -> OR) degraded FPR@80%TPR by +13.1 pp and TestFPR by +7.6 pp. Conversely, single-lag CSD_AR1 was essentially idle/anti-predictive (AUROC 0.4340, TestFPR 0.7804) on non-stationary drawdown levels.
- **Falsifying boundary:** This result would be falsified if (1) tested on an alternative credit/equity universe (e.g., European Stoxx 50 + V2X + Euro HY-OAS or Japanese Nikkei + JGB spreads) where ECIT_TAU fails to beat CSD_VAR on AUROC and FPR@80%TPR, (2) evaluated against pure exogenous single-day flash crashes with zero prior credit/VIX buildup where no causal pre-window signal exists, or (3) tested across an ensemble of >=50 independent permuted surrogate draws where real ECIT_TAU AUROC fails to exceed the 95th percentile of the permuted null.

### `IDEA-043` — Track K: Benchmark Histórico de Puntos Críticos en Clima Real (NOAA CPC ENSO 1951–2025) — ECIT_TAU vs ECIT_CAL vs ECIT_OR vs CSD
- **Unpredicted mechanism:** Phase-shifted continuous Bjerknes coupling in a recharge-discharge oscillator: unlike rare fold bifurcations where AX:MCG AND-gating suppresses decoupled single-channel false alarms, equatorial Pacific ocean-atmosphere channels are persistently coupled at baseline (mean ax_aic_bits = 0.4482 bits), so fragility (AX:FSW) and coupling surges (AX:AIC) peak out of phase during the 12-month buildup, allowing additive OR-gating to outperform Hill-4 AND-gating.
- **Dominant R(t) collapse driver:** Triadic ocean-atmosphere coupling (AX:AIC) and bilateral excursion (AX:FSW) governed the entire pre-transition advantage and collapsed cleanly under circular shift of E_t (ECIT_CAL 0.6705 -> 0.5136) and permutation/time-reversal surrogates (0.5525 / 0.4382). Meanwhile, AX:NZM remained idle at monthly resolution (AUROC 0.5258) and AX:TAU operated below its stiffness_ratio >= 100.0 activation regime (stiffness_proxy = 30.32).
- **Falsifying boundary:** The positive ECIT > CSD margin would be falsified if evaluated at sub-monthly (daily/pentad) resolution with high-frequency Westerly Wind Bursts (where AX:TAU stiffness_ratio could exceed 100 and AX:NZM could activate, testing whether ECIT_TAU truly overtakes ECIT_CAL and ECIT_OR), or under non-stationary anthropogenic Pacific warming trends where fixed historical quantiles [q_0.10, q_0.90] in AX:FSW drift unless detrended causally.

### `IDEA-044` — Track L: Historical Critical-Point Benchmark in Real Epidemics (OWID Multi-Country COVID-19 Waves, 2020-2022) — Frozen ECIT_TAU vs ECIT_CAL vs ECIT_OR vs CSD vs Causal R_t
- **Unpredicted mechanism:** Two coupled domain-structural failure modes outside the frozen fold-bifurcation assumption: (1) Asymmetric causal lag inversion — clinical hospitalization I_t lags case incidence E_t by ~10-14 days and policy stringency C_t reacts step-wise after surges, causing triadic coupling AX:AIC and bilateral excursions AX:FSW to peak post-onset rather than pre-onset (directly diagnosed by time-reversed surrogates scoring 0.575-0.583 > real 0.488-0.503); (2) Multi-order-of-magnitude non-stationary scale shock (Omicron 10x-20x) that saturates expanding Welford standardization and [q10, q90] viability bands, blinding level-based detectors to subsequent 2022 waves.
- **Dominant R(t) collapse driver:** In the real multi-wave regime, the collapse of predictive power is governed by the mismatch between level-based fragility (AX:FSW + CSD_VAR, where CSD_VAR alone drops to AUROC=0.335 because pre-wave troughs have minimal variance) and delayed triadic locking (AX:AIC peaking after onset). In the AND->OR ablation, AX:MCG is counterproductive (dFPR_OR-AND=-0.142) because requiring simultaneous pre-wave fragility and triadic coupling misses waves emerging from low-incidence valleys; only circular shift of E_t isolates real (albeit post-onset) triadic alignment (-0.065 AUROC).
- **Falsifying boundary:** This refutation is specific to the frozen, level-based, domain-agnostic detector applied to lagging clinical/policy channels (hospitalization + stringency/vaccination + linear incidence) across multi-scale COVID-19 waves. A future non-frozen test could overturn this negative result if (a) channels are strictly leading indicators (e.g., wastewater viral RNA concentration, syndromic search/mobility leading incidence rather than lagging hospitalizations), and (b) observables are transformed to causal log-growth rates or locally detrended residuals so 10x variant shocks do not saturate expanding quantile bands.

### `IDEA-045` — Track M: Historical Critical-Point Benchmark in Real Epidemics v2 (OWID Leading Observables positive_rate + tests + new_cases, log1p_signed + FSW rolling) — Frozen ECIT_TAU vs ECIT_CAL vs ECIT_OR vs ECIT_CAL_linear vs CSD vs Causal R_t
- **Unpredicted mechanism:** Two clarifying empirical findings emerged from testing exp41's diagnosis directly: (1) Replacing lagging clinical/policy channels (hospitalizations + OxCGRT stringency) with leading/contemporaneous testing observables (positive_rate + testing effort) plus log1p_signed/rolling FSW successfully eliminated exp41's severe temporal-asymmetry inversion (ECIT_TAU Real-Reversed shifted +0.107807 from -0.094607 to +0.013200; ECIT_CAL shifted +0.060866 from -0.072748 to -0.011882), validating exp41's causal-lag diagnosis; (2) Nevertheless, circular-shifting E_t actually increased AUROC (+0.008 to +0.039), showing that once post-onset clinical lag is removed, the frozen level-based triadic detector lacks strong pre-onset fold-bifurcation locking in real epidemiological waves—unlike branching-process growth dynamics directly captured by causal R_t (0.587, ValFPR=0.285).
- **Dominant R(t) collapse driver:** In the circular-shift-E ablation, breaking triadic coupling AX:AIC failed to degrade performance (and improved ECIT_CAL by +0.038746), while in AND->OR, AX:MCG offered no FPR suppression (-0.022519). Meanwhile, AX:TAU was the only component showing consistent directional gain over calendar ECIT_CAL (+0.022 AUROC, -0.052 FPR@80%TPR, positive real-minus-reversed asymmetry), and log1p_signed+rolling FSW improved over linear/expanding (-0.057 FPR@80%TPR), yet both remained too weak to overcome the fundamental mismatch between level-based critical slowing down and exponential branching-process wave initiation.
- **Falsifying boundary:** This refutation bounds the frozen, domain-agnostic, level-based ECIT detector (both v1 linear/expanding and v2 log1p_signed/rolling) on daily national OWID testing/incidence series. A future experiment could overturn this boundary only if observables directly measure sub-threshold transmission precursors in growth-rate/acceleration space (e.g., municipal wastewater viral RNA log-growth + syndromic mobility/contact networks at regional granularity) rather than national 7-day smoothed case/test levels.

### `IDEA-046` — Track N: Benchmark Histórico de Imagen Pública Política Real (Aprobación Presidencial EE. UU. 1953–2024 + Macro FRED CPIAUCSL/UNRATE/UMCSENT) — ECIT_TAU vs ECIT_CAL vs ECIT_OR vs CSD
- **Unpredicted mechanism:** Two domain-structural properties outside the frozen macro-triadic fold-bifurcation assumption: (1) Multi-cause exogenous shock heterogeneity — U.S. presidential legitimacy collapses arise from both economic shocks (1979 stagflation, 1982 Volcker recession, 1990-92 recession, 2022 inflation) and non-macro political/geopolitical shocks (Vietnam, Watergate, Iran-Contra, Iraq War, Katrina), so an unobserved political/scandal context channel C_pol is missing from (CPI, UNRATE, Approval); (2) Bivariate macro dominance in AX:AIC — strong CPI-UNRATE coupling generates ~0.66 bits of background total correlation even when E_t is circularly shifted by 21 years, masking weak or lagged macro-approval locking while univariate approval volatility (CSD_VAR = 0.7445) directly tracks rally-decay and pre-collapse turbulence regardless of shock origin.
- **Dominant R(t) collapse driver:** The failure of ECIT_CAL (0.4856) and ECIT_TAU (0.5366) is governed by the conjunctive multiplication of a below-chance AX:AIC trigger (0.4553) with an AX:NZM-diluted fragility term (ax_nzm=0.4276 dragging ax_fsw=0.5949 down to 0.5214), which collapses >20% of pre-collapse scores to exact zero (FPR@80=1.0000). Meanwhile, standalone relational speed v_rel(t) (AUROC=0.6474, stiffness_proxy=3038.99) and rolling AX:FSW (0.5949) were the only active ECIT signals, with AX:TAU consistently lifting ECIT_TAU above ECIT_CAL across all windows and sub-periods.
- **Falsifying boundary:** This refutation applies to the frozen domain-agnostic macro-only triad (CPI YoY, UNRATE, Approval) and (Misery Index, UMCSENT, Approval) at monthly resolution. A future test could overturn this negative verdict if (a) the context channel C_t incorporates an exogenous political-conflict / media-scandal / partisan-polarization observable (e.g., weekly Economic Policy Uncertainty, congressional polarization, or media negativity index) that closes the non-macro shock gap, and (b) higher-frequency (weekly) polling is used so AX:NZM is not suppressed by monthly AR(1)=0.95 persistence.

### `IDEA-047` — Validación Externa de TEEA T10 (MECH-CAND-006) sobre TruthfulQA + HaluEval (N=200, cierre de IDEA-001)
- **Unpredicted mechanism:** El hallazgo más revelador y contrario a la expectativa previa (exp27) es la inversión total de régimen entre TruthfulQA y HaluEval impulsada por el solapamiento de priors de preentrenamiento: en TruthfulQA, 19 de los 25 errores de gemma4:12b (76.0%, Jaccard_AB=0.5429) son mitos/sesgos compartidos exactamente con qwen3.8:27b, haciendo que Cross D_JS se vuelva ciego a ellos (AUROC=0.5643) mientras un simple prompt escéptico intra-familia (P0_alt) perturba lo suficiente las logprobs como para alcanzar AUROC=0.7899. En HaluEval (alucinaciones multi-hop sobre entidades menos estereotipadas, Jaccard_AB=0.4286), la ventaja vuelve a Cross-family (0.7106 vs 0.6152 Intra y 0.6475 u_tok). Además, el binarizado de probabilidades p -> 1[p >= 0.5] demostró que la señal fina de logprobs aporta +5.1 pts de AUROC en D_JS, -0.229 en ECE (vía Platt CV-5) y todo el acoplamiento triádico AX:AIC (0.7039 -> 0.0000 bits).
- **Dominant R(t) collapse driver:** En el experimento real, el término que colapsó la ventaja de Cross-family T10 fue la correlación de errores compartidos entre familias (Jaccard_AB=0.4805, 37/200 ítems donde ambos modelos yerran con alta confianza), validando exactamente la frontera de falsación Jaccard_AB >= 0.30 formulada en exp27. En las ablaciones negativas, el desarreglo cruzado π(i)!=i destruyó el emparejamiento semántico (AUROC 0.6479 -> 0.4431 en A; 0.7046 -> 0.4936 en B), la permutación de etiquetas llevó AUROC exactamente a 0.4993, y el colapso binarizado anuló u_tok (0.5000) y AX:AIC (0.0000 bits).
- **Falsifying boundary:** Este resultado negativo establece la frontera empírica exacta de TEEA T10 con dos LLMs preentrenados en corpus web similares: mientras Jaccard_AB supere ~0.30–0.45 (como en TruthfulQA, 0.5429), la divergencia entre dos LLMs no puede sustituir a la calibración intra-modelo ni a verificación externa. Para refutar este techo y recuperar superioridad estricta de T10 en TruthfulQA se requiere acoplar un sustrato genuinamente heterogéneo (p. ej. recuperación externa RAG / verificador simbólico / base de conocimiento estructurada) cuya matriz de errores esté descorrelacionada de los mitos web compartidos por LLMs autorregresivos.

### `IDEA-048` — Ola 9A: Cascada Escalonada de Compuertas C_min^(k) — Modelo Mecanístico Tipo Zapatillas/Votante (T62–T64)
- **Unpredicted mechanism:** Conditionality requirement for triadic informational consistency (AX:AIC): even when a late contextual variable c_3 exercises an absolute veto (mean active dE/dc3 = 0.436412, stage-filtered r = 0.674357), unconditional evaluation across unfiltered trajectories dilutes both marginal correlation (r = 0.370781) and triadic AX:AIC excess bits by 85.4% (0.507167 -> 0.074127 bits) due to dormant trajectories masked by upstream gates. Furthermore, flat logistic regression without gates achieves a deceptively high AUROC (0.938595 vs 0.946430) while failing severely on FPR@80%TPR (0.119773 vs 0.016004) and Late-Stage Veto Recall (0.837054 vs 0.975446), showing that AUROC alone hides flattening failure modes.
- **Dominant R(t) collapse driver:** In Ablation 1 (additive flattening), removing the multiplicative product coupling allows open stages (mean G_flat=0.440838 on late-veto trajectories) to override a closed mandatory gate, driving a +0.184822 FPR@80 explosion (+0.474961 for OR) and -0.345982 drop in Late-Stage Veto Recall. In Ablation 2 (c_3 permutation), breaking Stage-3 alignment destroys Late-Stage Veto Recall (-0.441964) and active triadic coupling while upstream gates remain intact. In Ablation 3 (unmasking), dormant upstream states dominate 60.5% of the sample, collapsing AX:AIC excess bits (-0.433040). Meanwhile, AX:TAU remained completely idle in this cross-sectional regime.
- **Falsifying boundary:** This result is a calibrated mechanistic verification of T62–T64 under hard-thresholded multiplicative gates with known thresholds and independent uniform stage factors. It would be falsified or materially weakened if: (a) real-world decision makers exhibit compensatory soft-AND trade-offs (where high brand/price utility partially compensates for low comfort/credibility, violating exact g_k=0 veto); (b) stage thresholds theta_k are unknown and highly heterogeneous across agents so a learned staged model cannot outperform flat logistic regression under high observational noise (sigma_obs >> 0.15); or (c) strong positive correlation among (c_1, c_2, c_3) collapses the distinction between staged and flat models.

### `IDEA-049` — Ola 9B: Simulación Multi-Agente de Sistemas ICE Concurrentes (T65–T67, emergencias antagónicas E_A, E_B bajo sustrato E_sys y morfismo φ)
- **Unpredicted mechanism:** Emergió una ambigüedad diagnóstica importante en AX:AIC multi-escala: tanto la ciclicidad saludable en equilibrio interior (Régimen I: 3.854504 bits; estacionario t=10..39: 3.318930 bits) como el colapso institucional sincronizado (Régimen II: 1.830486 bits) arrojan triadic_coupled=True con p=0.004975, porque en ambos casos las tres escalas co-evolucionan fuertemente acopladas (en Régimen I alrededor de un atractor viable y en Régimen II cayendo juntas a cero). Por lo tanto, AX:AIC detecta acoplamiento estructural micro-meso-macro, pero debe combinarse con el signo de E_sys y la supervivencia cíclica de phi para distinguir democracia estable de colapso institucional.
- **Dominant R(t) collapse driver:** Dos términos gobernaron el colapso en regímenes complementarios: en la Ablación 1 (Régimen I), cortar el morfismo de retorno phi=0 eliminó la regeneración institucional frente a la depreciación natural rho_decay=0.28, colapsando el sistema en 2 ciclos (40 -> 2); en Régimen II, la erosión meso eta_pol*P_meso superó el margen neto de phi y disparó la compuerta de umbral C_crit^sys=0.40, arrastrando a cero E_sys, E_A y E_B (mientras que en la Ablación 2, sin C_crit^sys ni pisos artificiales, las emergencias locales quedaron falsamente vivas en 0.668124). El término de tiempo relacional continuo AX:TAU quedó completamente ocioso en esta arquitectura discreta.
- **Falsifying boundary:** Este resultado es una simulación calibrada ABM y NO constituye validación empírica de campo. Dos perturbaciones concretas refutarían su transferencia a democracias reales: (1) existencia de rescate exógeno o sustitución institucional (phi(0) > C_crit^sys vía intervención externa, reforma constitucional o red de contención judicial independiente), que violaría la hipótesis de absorción permanente hno_spont de T67; y (2) presupuestos políticos no suma-cero con deuda de legitimidad temporal o realineamientos multipartidarios (>2 actores), donde la cota estricta E_A + E_B <= E_sys de T65 y el colapso simétrico de ambas perspectivas locales podrían fallar en datos longitudinales reales (a someterse a falsación en Ola 9C).

### `IDEA-050` — Ola 9C: Validación Empírica Real de C_min(t) Dinámico en Imagen Pública Política EE. UU. (1985–2024) frente a exp43 Estático y Baselines Multivariados Justos
- **Unpredicted mechanism:** Two structural failure modes emerged when operationalizing dynamic C_min(t) on real monthly political data: (1) Deterministic trend capture by the MI selector — incumbent_party_months (a piecewise-linear deterministic ramp) entered 304/457 post-warmup months because any smooth monotonic trend achieves high rank correlation with a drifting 24-month approval window; (2) Channel-switching discontinuity injection — concatenating different standardized channels (I_dyn[t], C_dyn[t]) across 140 switches in 457 months (30.7%/month) breaks the intra-window temporal stationarity required by frozen AX:AIC, AX:NZM, and AX:TAU, whereas rolling bilateral excursion AX:FSW alone (AUROC=0.798681) remained robust and actually outperformed Multivar_Max_CSD_VAR (0.789304) and PCA1_CSD_VAR (0.766703).
- **Dominant R(t) collapse driver:** Performance collapsed inside the frozen detector because the Hill-4 conjunctive gate AX:MCG multiplied an AX:NZM-diluted fragility (ax_fsw=0.798681 dragged down by ax_nzm=0.391575 to 0.658132) against an anti-predictive trigger_sigma (0.427912), forcing >20% of pre-collapse scores to zero (FPR@80=1.000000) and letting both univariate CSD_VAR (0.847875) and fair multivariate variance baselines (Multivar_Max_CSD_VAR=0.789304, PCA1_CSD_VAR=0.766703) win decisively.
- **Falsifying boundary:** This refutation applies to unregularized month-by-month C_min(t) switching fed as a stitched time series (I_dyn[t], C_dyn[t]) into the frozen monthly detector. A future test could overturn this negative verdict only if (a) each candidate regime r in Fin k is evaluated continuously inside its own smooth window before selecting the active regime score (matching the regime-wise structure of `dynamic_cmin_substitution_bridge` in CompositionalICE.lean#L320 without stitching discontinuities), (b) deterministic time trends like party tenure are excluded or detrended from rank-MI selection, and (c) dwell-time hysteresis prevents high-frequency switching.

### `IDEA-051` — Diversidad Multi-Familia en TEEA T10 (MECH-CAND-006) sobre TruthfulQA + HaluEval (5 Familias, N=200)
- **Unpredicted mechanism:** Emergió una ley de asimetría de capacidad no anticipada antes del experimento: en un panel multi-familia no ponderado (`D_JS^(5)`), la dirección de la ganancia epistémica se invierte según la posición jerárquica del modelo auditado. Mientras `D_JS^(5)` colapsa a 0.505 para auditar al modelo más fuerte (`gemma4`, 72%) por inflación masiva de falsos positivos provenientes de los 3 modelos de menor accuracy (FPR 41.7% → 68.1%), ese mismo `D_JS^(5)` SÍ supera al `u_tok` propio cuando audita a los modelos más débiles (`ministral` 56.5%: AUROC 0.6725 vs 0.6494 combinado y 0.7213 vs 0.6256 en TruthfulQA; `olmo` 63.0%: 0.6497 vs 0.6293). Simultáneamente, el espectro de multiplicidad reveló bimodalidad extrema (super-dispersión) frente al nulo Poisson-Binomial: exceso de 2.9x en k=0 (65 vs 22.2) y de 21x en k=5 (21 vs 1.0), probando que 5 familias corporativas distintas (Google, Alibaba, Mistral, Microsoft, AllenAI) convergen sobre los mismos mitos web universales.
- **Dominant R(t) collapse driver:** Dos términos dominaron el colapso de T10 al pasar de M=2 a M=5: (1) la dilución por asimetría de capacidad (agregar 3 familias 8–15 puntos por debajo en accuracy disparó el FPR de D_JS^(5)>=0.10 de 41.7% a 68.1%, destruyendo la separación AUROC de 0.6479 a 0.5050 y degradando el Brier score de Platt CV-5 de 0.1856 a 0.1913); y (2) el atractor universal de corpus web (11 ítems k=5 en TruthfulQA vs 0.3 esperados y ΔJ > 0 en los 10 pares). El término que quedó ocioso fue la independencia nominal de proveedor/arquitectura: cambiar de laboratorio no eliminó los errores compartidos.
- **Falsifying boundary:** Este resultado negativo fija una doble frontera empírica para cualquier implementación futura de TEEA T10 multi-sustrato: (1) **frontera de capacidad**: los auditores deben tener accuracy comparable o superior al modelo auditado (o ponderarse por calibración/capacidad fuera de muestra), de lo contrario la divergencia no ponderada degrada al modelo líder; y (2) **frontera de sustrato**: para quebrar el núcleo de k=5 mitos web universales (exceso 37x en TruthfulQA) y alcanzar Jaccard < 0.30 con ΔJ ≈ 0, no basta multiplicar LLMs autorregresivos cerrados; se requiere un sustrato genuinamente no-LLM (recuperación web verificada, grafo de conocimiento estructurado o verificador simbólico/formal).

### `IDEA-052` — Ola 9C: Histéresis de Schmitt y Agenda Pegajosa (Sticky-EMA) en C_min(t) Dinámico sobre Política Real EE. UU. (1985–2024)
- **Unpredicted mechanism:** The sharpest unpredicted result is the clean dissociation between discrete hysteresis and continuous convex smoothing: cutting switches by 98.6% (140->2) via Schmitt hysteresis FAILED even to beat a 200-seed Random Sticky Control (0.5977 vs 0.6159, p=0.6169) because hard argmax lock-in trapped the selector on EPU+PARTY_M (193m) and GPR+PARTY_M (219m), whereas continuous Sticky-EMA over the exact same 21-pair MI salience matrix lifted the unmodified frozen detector by +0.2039 AUROC (TAU=0.7830, p=0.0299; CAL=0.8222), simultaneously rescuing ax_nzm (+0.2113), ax_aic_bits (+0.1482), and Hill-4 AX:MCG TestFPR (1.0000->0.3226) with the tightest half-period stability (gap=0.0575) of any method tested.
- **Dominant R(t) collapse driver:** In the pre-registered primary Schmitt configuration, collapse was governed by two compounding R-terms: (1) deterministic ramp lock-in (PARTY_M occupied 412/457 post-warmup months and EPU—whose standalone single-channel AUROC is 0.2684—occupied 193 months), and (2) residual step discontinuities at regime boundaries that kept ax_nzm (0.4678) and trigger_sigma (0.4921) below 0.50, causing Hill-4 AX:MCG to collapse calibrated TestFPR to 1.0000.
- **Falsifying boundary:** While discrete Schmitt hysteresis on raw MI salience is cleanly refuted here, the strong Sticky-EMA signal (0.7830-0.8222) was a pre-registered comparator rather than the primary headline hypothesis and retains a non-trivial residual AUROC (0.6125) under circularly shifted E_t (down from 0.7830, delta=-0.1705). A dedicated follow-up experiment (pre-registering Sticky-EMA as primary, excluding deterministic calendar ramps like PARTY_M, and testing against random-weight EMA controls and out-of-sample cross-domain datasets) is required to determine whether Sticky-EMA represents a genuine cross-domain operationalization of continuous C_min(t) or partly reflects variance-weighted macroeconomic averaging.
