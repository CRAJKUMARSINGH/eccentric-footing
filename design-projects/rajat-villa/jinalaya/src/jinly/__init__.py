"""JINLY — Jinalaya review / revise / derive spine (implements CODE-JUNCTION/VEN.txt).

Package layout follows VEN.txt Part B/C/I:

    analyse/fingerprint.py   derive the vendor record grammar by similitude (C.3)
    io/reader.py             text -> IR, map-driven (C.2)
    io/writer.py             IR  -> text, template + field map (C.2)
    review/rules.py          rule registry, Part D catalog (D.2)
    review/decide.py         OK / OK-WITH-NOTES / REVISE / REJECT (Part F)
    version.py               revision law, *0 is reserved (B.1)
    cli.py                   `jinly init|freeze|fingerprint|parse|review|status`

Nothing here talks to raw vendor text except io/reader and io/writer.
"""

__all__ = ["version", "io", "analyse", "review"]
__version__ = "1.0.0"
