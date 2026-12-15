"""Which lines are code and therefore exempt from prose rules."""


def code_mask(lines):
    fence = in_indent = False
    prev_blank = True
    for line in lines:
        if line.lstrip().startswith("```"):
            fence = not fence
            in_indent = False
            yield True
            prev_blank = False
            continue
        if fence:
            yield True
            prev_blank = False
            continue
        if not line.strip():
            in_indent = False
            yield False
            prev_blank = True
            continue
        if line.startswith("    ") and (in_indent or prev_blank):
            in_indent = True
            yield True
        else:
            in_indent = False
            yield False
        prev_blank = False
