import sys
sys.path.insert(0, '.')
from scripts.generate_edge_footing_designs import (
    strap_check, FY, TAU_BD_TENSION, STRAP_BAR, COVER_MM_STRAP
)

expected_Ld = round((FY / (4.0 * TAU_BD_TENSION)) * (STRAP_BAR * 1000.0), 1)
print(f"Expected Ld_mm = {expected_Ld}")

# Minimal sd – set Mu/bw/d/aprov/span to None so checks 1/2/4/5 are skipped
sd_base = dict(
    Mu=None, bw=None, d=None, aprov=None, span=None,
    Vu=0, D=0.8, nt=4, tv=0, tc=400, sv=200,
    over=False, long_span=False,
)

# TEST A: deep pads – straight anchorage passes both ends
r = strap_check(sd_base, D_pad_near_m=1.2, D_pad_far_m=1.2)
assert r['Ld_mm'] == expected_Ld,   f"Ld mismatch: {r['Ld_mm']}"
assert r['anch_near_ok'] is True,   f"near should pass"
assert r['anch_far_ok']  is True,   f"far should pass"
assert r['anch_hook_note'] is None, f"no hook note expected: {r['anch_hook_note']}"
print("TEST A PASS — deep pads, straight anchorage OK")

# TEST B: near pad 1 mm below Ld → hook sufficient
avail_need  = expected_Ld - 1
D_near_hook = (avail_need + COVER_MM_STRAP) / 1000.0
r = strap_check(sd_base, D_pad_near_m=D_near_hook, D_pad_far_m=1.2)
assert r['anch_near_ok'] is True,          "hook should rescue near pad"
assert r['anch_hook_note'] is not None,    "hook note must be set"
assert "hook OK" in r['anch_hook_note'],   f"expected 'hook OK' in note: {r['anch_hook_note']}"
print("TEST B PASS — near pad rescued by hook")

# TEST C: near pad below Ld_hook → fails entirely
Ld_hook    = 0.67 * expected_Ld
avail_fail = Ld_hook - 1
D_near_fail = (avail_fail + COVER_MM_STRAP) / 1000.0
r = strap_check(sd_base, D_pad_near_m=D_near_fail, D_pad_far_m=1.2)
assert r['anch_near_ok'] is False,                 "should fail even with hook"
assert r['anch_hook_note'] is not None,            "hook note must be set"
assert "hook also insufficient" in r['anch_hook_note'], f"expected hook-fail: {r['anch_hook_note']}"
print("TEST C PASS — near pad fails straight and hook")

# TEST D: far pad fails, near passes
r = strap_check(sd_base, D_pad_near_m=1.2, D_pad_far_m=D_near_fail)
assert r['anch_near_ok'] is True,   "near should still pass"
assert r['anch_far_ok']  is False,  "far should fail"
assert r['anch_hook_note'] is not None
assert "far pad" in r['anch_hook_note'], f"expected 'far pad' in note: {r['anch_hook_note']}"
print("TEST D PASS — far pad fails, near passes")

print("ALL ANCHORAGE TESTS PASSED")
