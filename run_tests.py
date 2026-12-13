import subprocess, sys, os
env = os.environ.copy()
env['STRUDS_DPI'] = '72'
r = subprocess.run(
    [sys.executable, '-B', '-m', 'pytest', 'tests/', '--tb=line', '-q'],
    capture_output=True, text=True,
    cwd=r'e:\Rajkumar\eccentric-footing\struds-design-automation',
    env=env, timeout=180
)
out = r.stdout + r.stderr
with open(r'e:\Rajkumar\eccentric-footing\test_final2.log', 'w', encoding='utf-8') as f:
    f.write(out + f'\nEXIT: {r.returncode}\n')
# print last summary lines only
lines = out.splitlines()
for ln in lines:
    if any(x in ln for x in ['passed','failed','error','FAILED','ERROR','short test']):
        try: print(ln)
        except: pass
print('EXIT:', r.returncode)
