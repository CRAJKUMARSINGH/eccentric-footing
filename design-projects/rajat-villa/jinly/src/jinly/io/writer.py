def emit(ir, template, field_map, path):
    """template: list of record kinds in order. field_map: kind -> [(col, fmt, key)]"""
    lines = []
    for kind in template:
        for rec in ir.get(kind, []):
            row = [" "] * max(c + 1 for c, _, _ in field_map[kind])
            for col, fmt, key in field_map[kind]:
                val = rec.get(key)
                if val is None: raise ValueError(f"{kind}: missing {key}")
                s = fmt.format(val)
                row[col:col+len(s)] = s
            lines.append("".join(row).rstrip())
    open(path, "w", encoding="latin-1", newline="
").write("
".join(lines))
