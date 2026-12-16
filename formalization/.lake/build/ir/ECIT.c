// Lean compiler output
// Module: ECIT
// Imports: Init ECIT.Triad ECIT.RelationalTime ECIT.Models ECIT.Persistence ECIT.TEEA ECIT.PCP ECIT.MRU ECIT.ForceEnergyField ECIT.NavierStokes ECIT.RCalibration ECIT.Audit
#include <lean/lean.h>
#if defined(__clang__)
#pragma clang diagnostic ignored "-Wunused-parameter"
#pragma clang diagnostic ignored "-Wunused-label"
#elif defined(__GNUC__) && !defined(__CLANG__)
#pragma GCC diagnostic ignored "-Wunused-parameter"
#pragma GCC diagnostic ignored "-Wunused-label"
#pragma GCC diagnostic ignored "-Wunused-but-set-variable"
#endif
#ifdef __cplusplus
extern "C" {
#endif
lean_object* initialize_Init(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_Triad(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_RelationalTime(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_Models(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_Persistence(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_TEEA(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_PCP(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_MRU(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_ForceEnergyField(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_NavierStokes(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_RCalibration(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_Audit(uint8_t builtin, lean_object*);
static bool _G_initialized = false;
LEAN_EXPORT lean_object* initialize_ECIT(uint8_t builtin, lean_object* w) {
lean_object * res;
if (_G_initialized) return lean_io_result_mk_ok(lean_box(0));
_G_initialized = true;
res = initialize_Init(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_Triad(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_RelationalTime(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_Models(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_Persistence(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_TEEA(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_PCP(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_MRU(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_ForceEnergyField(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_NavierStokes(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_RCalibration(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_Audit(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
return lean_io_result_mk_ok(lean_box(0));
}
#ifdef __cplusplus
}
#endif
