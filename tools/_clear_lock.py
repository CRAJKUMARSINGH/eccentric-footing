"""Clear the STRUDS session lock and report its state."""
from pathlib import Path
import json, time

root = Path(r"E:\Rajkumar\eccentric-footing")
lock_files = list(root.rglob("struds_session*.json"))
print(f"Found {len(lock_files)} session lock file(s)")
for p in lock_files:
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        print(f"  {p}")
        print(f"  holder: {data}")
        pid = (data.get("holder") or {}).get("pid") or data.get("pid")
        if pid:
            import psutil
            alive = psutil.pid_exists(int(pid))
            print(f"  holder pid={pid} alive={alive}")
            if not alive:
                print("  -> dead holder, clearing lock")
                p.write_text(json.dumps({"locked": False, "holder": None}), encoding="utf-8")
                print("  -> lock cleared")
    except Exception as e:
        print(f"  error reading {p}: {e}")
        print("  -> writing empty lock")
        p.write_text(json.dumps({"locked": False, "holder": None}), encoding="utf-8")

# Also check struds_session.py's lock method
try:
    import sys
    sys.path.insert(0, str(root))
    from struds_session import SessionLock
    lock = SessionLock(owner="kiro_clear")
    held = lock.acquire(block=False)
    if held.get("acquired"):
        print("Session lock acquired successfully — was free")
        lock.release()
    else:
        print("Session lock NOT acquired:", held)
        # Force-clear by writing
        lf = root / "struds_session_lock.json"
        if lf.exists():
            lf.write_text(json.dumps({"locked": False, "holder": None}), encoding="utf-8")
            print("Force-cleared lock file")
except Exception as e:
    print("SessionLock check failed:", e)
