// Lean compiler output
// Module: ECIT.ForceEnergyField
// Imports: Init Mathlib.Analysis.SpecialFunctions.Sqrt ECIT.PCP ECIT.RelationalTime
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
LEAN_EXPORT lean_object* l_ECIT_hessianQuad2D(lean_object*, lean_object*, lean_object*, lean_object*, lean_object*);
lean_object* l_Nat_cast___at_Real_instNatCast___spec__2(lean_object*);
lean_object* l_npowRec___at_Real_commRing___spec__2(lean_object*, lean_object*);
static lean_object* l_ECIT_hessianQuad2D___closed__1;
lean_object* l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_660_(lean_object*, lean_object*);
lean_object* l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_976_(lean_object*, lean_object*);
static lean_object* _init_l_ECIT_hessianQuad2D___closed__1() {
_start:
{
lean_object* x_1; lean_object* x_2; 
x_1 = lean_unsigned_to_nat(2u);
x_2 = l_Nat_cast___at_Real_instNatCast___spec__2(x_1);
return x_2;
}
}
LEAN_EXPORT lean_object* l_ECIT_hessianQuad2D(lean_object* x_1, lean_object* x_2, lean_object* x_3, lean_object* x_4, lean_object* x_5) {
_start:
{
lean_object* x_6; lean_object* x_7; lean_object* x_8; lean_object* x_9; lean_object* x_10; lean_object* x_11; lean_object* x_12; lean_object* x_13; lean_object* x_14; lean_object* x_15; lean_object* x_16; 
x_6 = lean_unsigned_to_nat(2u);
lean_inc(x_4);
x_7 = l_npowRec___at_Real_commRing___spec__2(x_6, x_4);
x_8 = l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_976_(x_1, x_7);
x_9 = l_ECIT_hessianQuad2D___closed__1;
x_10 = l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_976_(x_9, x_2);
x_11 = l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_976_(x_10, x_4);
lean_inc(x_5);
x_12 = l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_976_(x_11, x_5);
x_13 = l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_660_(x_8, x_12);
x_14 = l_npowRec___at_Real_commRing___spec__2(x_6, x_5);
x_15 = l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_976_(x_3, x_14);
x_16 = l_Real_definition____x40_Mathlib_Data_Real_Basic___hyg_660_(x_13, x_15);
return x_16;
}
}
lean_object* initialize_Init(uint8_t builtin, lean_object*);
lean_object* initialize_Mathlib_Analysis_SpecialFunctions_Sqrt(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_PCP(uint8_t builtin, lean_object*);
lean_object* initialize_ECIT_RelationalTime(uint8_t builtin, lean_object*);
static bool _G_initialized = false;
LEAN_EXPORT lean_object* initialize_ECIT_ForceEnergyField(uint8_t builtin, lean_object* w) {
lean_object * res;
if (_G_initialized) return lean_io_result_mk_ok(lean_box(0));
_G_initialized = true;
res = initialize_Init(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_Mathlib_Analysis_SpecialFunctions_Sqrt(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_PCP(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_ECIT_RelationalTime(builtin, lean_io_mk_world());
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
l_ECIT_hessianQuad2D___closed__1 = _init_l_ECIT_hessianQuad2D___closed__1();
lean_mark_persistent(l_ECIT_hessianQuad2D___closed__1);
return lean_io_result_mk_ok(lean_box(0));
}
#ifdef __cplusplus
}
#endif
