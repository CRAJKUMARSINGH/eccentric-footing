"""Evidence and scope rules shared by the two local workflow endpoints."""
import hashlib
import json
import os
import re
from pathlib import Path

FAMILIES = "JKLMNOPQRST"
STAGES = ("decode", "draft", "run", "list", "design", "aggregate")


def runs_root():
    configured = os.getenv("STRUDS_RUNS_ROOT")
    if configured:
        return Path(configured).resolve()
    for parent in Path(__file__).resolve().parents:
        if (parent / "STRUDS-RUNBOOK.md").is_file():
            return (parent / "output" / "runs").resolve()
    raise ValueError("Set STRUDS_RUNS_ROOT to the desktop output/runs directory.")


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot(run_id, count, *, root=None, stage_only=None, version="1"):
    """Reject stale, missing, explicitly unsuccessful or delegated work."""
    if not isinstance(run_id, str) or not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", run_id):
        raise ValueError("Use the attested desktop run ID, for example 20261221T065525Z.")
    root = runs_root() if root is None else Path(root).resolve()
    folder = (root / run_id).resolve()
    if folder.parent != root:
        raise ValueError("Invalid run directory.")
    files = {}

    def checked(relative):
        if not isinstance(relative, str) or not relative or ":" in relative or Path(relative).anchor:
            raise ValueError("Expected a run-relative path with forward slashes.")
        relative = relative.replace(chr(92), "/")
        if ".." in Path(relative).parts:
            raise ValueError("Run evidence must remain inside the run directory.")
        path = (folder / relative).resolve()
        if not path.is_relative_to(folder) or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing or invalid run evidence: {relative}")
        files[relative] = file_digest(path)
        return path

    def record(relative):
        path = checked(relative)
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError(f"Invalid record: {relative}")
        return path, data

    try:
        _, agent = record("AGENT.json")
        if not agent.get("agent") or not agent.get("opened") or str(agent.get("runbook_version")) != version:
            raise ValueError("Missing attestation or unsupported runbook version.")
        if stage_only is not None and stage_only not in STAGES:
            raise ValueError("Unknown receipt stage.")
        for stage in ((stage_only,) if stage_only else STAGES[:count]):
            receipt, info = record(f"receipts/{stage}.json")
            evidence = info.get("evidence")
            description = str(info.get("phase", "")).lower().replace("-", " ").replace("_", " ")
            if (any(term in description for term in ("dry run", "pending", "draft only", "simulated"))
                    or info.get("stage") != stage or not isinstance(evidence, list) or not evidence
                    or any(info.get(k) for k in ("dry_run", "draft_only", "blocking", "blocked", "failed"))
                    or any(k in info and info[k] is not True for k in ("confirmed", "ok"))
                    or (stage_only is None and info.get("design_ok") is False)
                    or str(info.get("status", "OK")).lower() not in
                    {"ok", "done", "closed", "pass", "success", "completed", "verified"}):
                raise ValueError(f"Unverified {stage} receipt. Resolve the failure or missing evidence.")
            for item in evidence:
                path = checked(item)
                relative = path.relative_to(folder)
                if relative.parts[0].lower() in {"receipts", "agent.json"}:
                    raise ValueError("A receipt or attestation cannot serve as a deliverable.")
                if path.stat().st_mtime_ns > receipt.stat().st_mtime_ns:
                    raise ValueError(f"Stale {stage} receipt. Rerun the affected stage.")
            if stage == "aggregate" and "index.html" not in evidence:
                raise ValueError("The aggregate receipt must cover index.html.")
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Cannot read the desktop run evidence. Check files and permissions.") from exc
    return files


def current(job, step):
    if step not in job["done"]:
        raise ValueError(f"Complete step {step} first.")
    return job["history"][job["done"][step]]


def check_run(job, final=False):
    run_id = current(job, "G").get("run_id")
    if not run_id:
        raise ValueError("Reopen G to link an attested run.")
    files = snapshot(run_id, 6 if final else 3)
    for step in ("G", "H", "U"):
        if step in job["done"]:
            prior = current(job, step).get("run_files")
            if not prior or any(files.get(k) != v for k, v in prior.items()):
                raise ValueError(f"Desktop evidence changed. Reopen {step} and repeat downstream checks.")
    return files


def scope_map(raw):
    if not isinstance(raw, dict) or set(raw) != set(FAMILIES):
        raise ValueError("Record the scope of all component families J through T.")
    scope = {}
    for code, value in raw.items():
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 1000:
            raise ValueError(f"Enter marks, schedule IDs or N/A for {code}.")
        names = [name.strip() for name in value.split(",")]
        if not all(names) or len(set(map(str.casefold, names))) != len(names):
            raise ValueError(f"Empty or duplicate mark in {code}.")
        if any(n.casefold() == "n/a" for n in names) and len(names) != 1:
            raise ValueError("Enter either an applicable schedule or N/A.")
        scope[code] = ", ".join(names)
    if all(v.casefold() == "n/a" for v in scope.values()):
        raise ValueError("At least one component family must be in scope.")
    return scope


def review_ids(raw):
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 2000:
        raise ValueError("Record finding IDs or NONE for a clean review.")
    if raw.strip().upper() == "NONE":
        return []
    ids = [v.strip().upper() for v in raw.split(",")]
    if (len(set(ids)) != len(ids) or "NONE" in ids
            or not all(re.fullmatch(r"[A-Z0-9_.-]{1,64}", v) for v in ids)):
        raise ValueError("Use unique comma-separated finding IDs.")
    return ids
