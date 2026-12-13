import subprocess, sys, os
env = os.environ.copy()
env['STRUDS_DPI'] = '72'
env['STRUDS_GOLDEN'] = 'update'   # regenerate all golden files at new DPI
r = subprocess.run(
    [sys.executable, '-B', '-m', 'pytest',
     'tests/golden/', '--tb=short', '-q'],
    capture_output=True, text=True,
    cwd=r'e:\Rajkumar\eccentric-footing\struds-design-automation',
    env=env, timeout=180
)
out = r.stdout + r.stderr
with open(r'e:\Rajkumar\eccentric-footing\golden_update.log', 'w', encoding='utf-8') as f:
    f.write(out)
    f.write(f'\nEXIT: {r.returncode}\n')
lines = out.splitlines()
for ln in lines[-20:]:
    try: print(ln)
    except: pass
print('EXIT:', r.returncode)
