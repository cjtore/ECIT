// Lean compiler output
// Module: ECIT.RCalibration
// Imports: Init ECIT.Persistence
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
lean_object* l_npowRec___at_Real_commRing___spec__2(lean_object*, lean_object*);
lean_object* l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_660_(lean_object*, lean_object*);
LEAN_EXPORT lean_object* l_ECIT_persistenceVal(lean_object*, lean_object*, lean_object*, lean_object*);
lean_object* l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_976_(lean_object*, lean_object*);
LEAN_EXPORT lean_object* l_ECIT_persistenceVal(lean_object* x_1, lean_object* x_2, lean_object* x_3, lean_object* x_4) {
_start:
{
lean_object* x_5; lean_object* x_6; lean_object* x_7; lean_object* x_8; lean_object* x_9; lean_object* x_10; lean_object* x_11; lean_object* x_12; lean_object* x_13; lean_object* x_14; 
x_5 = lean_ctor_get(x_1, 0);
lean_inc(x_5);
x_6 = lean_unsigned_to_nat(2u);
x_7 = l_npowRec___at_Real_commRing___spec__2(x_6, x_2);
x_8 = l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_976_(x_5, x_7);
x_9 = lean_ctor_get(x_1, 1);
lean_inc(x_9);
x_10 = l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_976_(x_9, x_3);
x_11 = l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_660_(x_8, x_10);
x_12 = lean_ctor_get(x_1, 2);
lean_inc(x_12);
lean_dec(x_1);
x_13 = l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_976_(x_12, x_4);
x_14 = l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_660_(x_11, x_13);
return x_14;
}
}
lean_object* initialize_Init(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_Persistence(uint8_t builtin, lean_object*);
static bool _G_initialized = false;
LEAN_EXPORT lean_object* initialize_ECIT_RCalibration(uint8_t builtin, lean_object* w) {
lean_object * res;
if (_G_initialized) return lean_io_result_mk_ok(lean_box(0));
_G_initialized = true;
res = initialize_Init(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_Persistence(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
return lean_io_result_mk_ok(lean_box(0));
}
#ifdef __cplusplus
}
#endif
