import sys, subprocess
r = subprocess.run(
    [sys.executable, "-c", """
import sys
sys.path.insert(0,'src')
sys.path.insert(0,'.')
from struds.components import eccentric_footing as ef
from scripts.generate_edge_footing_designs import outer_overhang

results = []

# G35
try:
    out35 = ef.design(300.0, length_mm=1400, width_mm=1300, depth_mm=600,
                      position='corner', net_sbc_kpa=250.0)
    results.append('G35 OK feasible=%s outer_overhang=%.1f' % (out35['feasible'], out35['geometry']['outer_overhang_mm']))
except Exception as e:
    results.append('G35 FAIL %s %s' % (type(e).__name__, str(e)[:200]))

# G39/G43
need = ef._min_overhang(462.82, 263.5, 600.0, 25.0, 230.0, 300.0, 'edge_y')
gen = outer_overhang(462.82, 'edge_y', 230.0, 300.0, 0.6)
results.append('G39 need=%s <=300? %s' % (need, need <= 300.0))
results.append('G43 gen=%smm module=%smm match:%s' % (gen*1000, need, abs(gen - need/1000.0) < 1e-9))

# G48/G49
out48 = ef.check(2800.0, length_mm=2000, width_mm=2000, depth_mm=300, sbc_gross_kpa=800.0)
c = out48['checks']
top_prov = out48['mesh']['along_x_top']['provided_mm2']
results.append('G48 flexure_x_ok=%s asc=%s' % (c['flexure_x_ok'], c['flexure_x_asc_mm2']))
results.append('G49 top_prov=%s asc=%s pass:%s' % (top_prov, c['flexure_x_asc_mm2'], top_prov >= c['flexure_x_asc_mm2']))
results.append('G58/G59 governing=%s' % out48['governing'])

# G60
out60 = ef.check(4000.0, length_mm=2000, width_mm=350, depth_mm=300, net_sbc_kpa=250.0)
results.append('G60 along_x n=%s along_y n=%s' % (out60['mesh']['along_x']['n'], out60['mesh']['along_y']['n']))

# G61
try:
    out61 = ef.design(4000.0, length_mm=2000, width_mm=350, depth_mm=300,
                      net_sbc_kpa=250.0, max_depth_mm=900.0)
    results.append('G61 depth=%s >300? %s' % (out61['geometry']['depth_mm'], out61['geometry']['depth_mm'] > 300))
except Exception as e:
    results.append('G61 FAIL %s %s' % (type(e).__name__, str(e)[:200]))

# G65
try:
    a = ef.check(300.0, length_mm=1400, width_mm=1300, depth_mm=600,
                 position='corner', net_sbc_kpa=250.0)['geometry']['outer_overhang_mm']
    b = ef.design(300.0, length_mm=1400, width_mm=1300, depth_mm=600,
                  position='corner', net_sbc_kpa=250.0)['geometry']['outer_overhang_mm']
    results.append('G65 a=%s b=%s match:%s' % (a, b, a == b))
except Exception as e:
    results.append('G65 FAIL %s' % str(e)[:200])

# G32
c32 = ef.check(2800.0, length_mm=2000, width_mm=2000, depth_mm=300, sbc_gross_kpa=800.0)['checks']
results.append('G32 ast_capped=%s has_note:%s' % (c32['flexure_x_ast_capped'], 'flexure x' in (c32['detail_note'] or '')))

print('\\n'.join(results))
"""],
    cwd="E:/Rajkumar/eccentric-footing",
    capture_output=True, text=True, timeout=120
)
with open(r"E:\Rajkumar\eccentric-footing\_probe8b_result.txt", "w", encoding="utf-8") as f:
    f.write(r.stdout + r.stderr)
print("done")
