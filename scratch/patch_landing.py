#!/usr/bin/env python3
"""Patch structcalc_landing.html:
1. Add validateDSL() function to the script section
2. Add /app/ link to footer
3. Add DSL validate panel before the generate buttons
"""
from pathlib import Path

src = Path('structcalc_landing.html').read_text(encoding='utf-8')

# 1. Add validateDSL() JS function before the closing </script>
DSL_JS = """
// ── Validate DSL against Lark grammar ────────────────────────────────────────
async function validateDSL() {
  const text = document.getElementById('dsl-input')?.value || '';
  if (!text.trim()) {
    document.getElementById('dsl-result').textContent = 'Nothing to validate';
    return;
  }
  document.getElementById('dsl-result').textContent = 'Checking...';
  document.getElementById('dsl-result').style.color = 'var(--mid)';
  try {
    const r = await fetch('/parse', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({text}),
    });
    const d = await r.json();
    const diagEl = document.getElementById('dsl-diags');
    if (d.ok) {
      document.getElementById('dsl-result').textContent =
        `OK — ${d.nodes} node(s), ${d.warnings.length} warning(s)`;
      document.getElementById('dsl-result').style.color = 'var(--ok)';
      diagEl.style.display = d.warnings.length ? 'block' : 'none';
      diagEl.innerHTML = d.warnings.map(w => `<div style="color:#996600">${esc(w)}</div>`).join('');
    } else {
      document.getElementById('dsl-result').textContent =
        `${d.errors.length} error(s)`;
      document.getElementById('dsl-result').style.color = 'var(--warn)';
      diagEl.style.display = 'block';
      diagEl.innerHTML = [...d.errors.map(e => `<div style="color:#cc0000"><b>${esc(e)}</b></div>`),
                          ...d.warnings.map(w => `<div style="color:#996600">${esc(w)}</div>`)].join('');
    }
  } catch(e) {
    document.getElementById('dsl-result').textContent = 'Server not reachable';
    document.getElementById('dsl-result').style.color = 'var(--warn)';
  }
}
"""

# 2. Add validate panel before the generate buttons div
VALIDATE_PANEL = """        <!-- DSL Validate panel (Lark grammar) -->
        <div style="border:1px solid #bbb;border-radius:4px;padding:12px;
             margin-bottom:16px;background:#fafafa">
          <b style="font-size:12px">Validate instruction.txt (Lark grammar)</b>
          <p class="small" style="color:var(--mid);margin:4px 0 6px">
            Paste DSL instructions. Grammar errors will block the PDF build.
          </p>
          <textarea id="dsl-input" style="width:100%;height:72px;font-family:monospace;
            font-size:11px;border:1px solid #ccc;border-radius:3px;padding:5px;resize:vertical"
            placeholder="COLUMN C1  size=230x300 grade=M25 steel=Fe415 from=+0.000 to=+3.300 grid=A1 group=CG-1 zone=Z3"></textarea>
          <div style="display:flex;gap:8px;margin-top:5px;align-items:center">
            <button onclick="validateDSL()" style="padding:5px 12px;font-size:12px;
              font-weight:600;background:#1a1a8c;color:#fff;border:none;border-radius:3px;
              cursor:pointer">Validate</button>
            <span id="dsl-result" class="small" style="color:var(--mid)">Not checked</span>
          </div>
          <div id="dsl-diags" style="display:none;margin-top:5px;font-size:11px;
            font-family:monospace;background:#fff;border:1px solid #ddd;border-radius:3px;
            padding:5px;max-height:72px;overflow-y:auto"></div>
        </div>
"""

changed = False

# Insert validateDSL() before </script>
if 'validateDSL' not in src:
    src = src.replace('</script>', DSL_JS + '\n</script>', 1)
    changed = True
    print('Added validateDSL() JS')

# Insert validate panel before the gen-buttons div
if 'dsl-input' not in src:
    src = src.replace('<div class="gen-buttons">', VALIDATE_PANEL + '<div class="gen-buttons">', 1)
    changed = True
    print('Added DSL validate panel')

# Add /app/ link to nav if not present
if '/app/' not in src:
    src = src.replace(
        '<li><a href="#codes">Codes</a></li>',
        '<li><a href="#codes">Codes</a></li>\n    <li><a href="/app/" target="_blank">Calculator</a></li>'
    )
    changed = True
    print('Added /app/ nav link')

if changed:
    Path('structcalc_landing.html').write_text(src, encoding='utf-8')
    print('structcalc_landing.html updated')
else:
    print('No changes needed')
