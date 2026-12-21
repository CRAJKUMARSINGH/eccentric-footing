"""Transaction journal. Every applied line is reversible."""
from __future__ import annotations

import json
import secrets
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


class TxnError(Exception):
    pass


@dataclass(slots=True)
class Op:
    kind: str          # insert | update | delete
    table: str
    key: dict
    before: dict | None
    after: dict | None


class Journal:
    def __init__(self, root: Path) -> None:
        self.dir = root / ".struds" / "txn"
        self.dir.mkdir(parents=True, exist_ok=True)

    def open(self) -> str:
        return "TX-" + secrets.token_hex(4)

    def commit(self, txid: str, ops: list[Op], note: str = "") -> Path:
        path = self.dir / f"{txid}.json"
        path.write_text(json.dumps({
            "txid": txid, "ts": datetime.now(timezone.utc).isoformat(),
            "note": note, "ops": [asdict(o) for o in ops],
        }, indent=2))
        return path

    def load(self, txid: str) -> list[Op]:
        path = self.dir / f"{txid}.json"
        if not path.exists():
            raise TxnError(f"no such transaction {txid}")
        raw = json.loads(path.read_text())
        return [Op(**o) for o in raw["ops"]]

    def reverse(self, txid: str) -> list[Op]:
        """Inverse ops, in reverse order."""
        out: list[Op] = []
        for o in reversed(self.load(txid)):
            if o.kind == "insert":
                out.append(Op("delete", o.table, o.key, o.after, None))
            elif o.kind == "delete":
                out.append(Op("insert", o.table, o.key, None, o.before))
            else:
                out.append(Op("update", o.table, o.key, o.after, o.before))
        return out