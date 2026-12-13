"""Starter modules for the auto-struct deploy pack.

These are small, dependency-free seeds meant to be dropped into a fresh checkout:

* :mod:`statements_grammar` — statement grammar + correction loop
* :mod:`excel_nodes`        — Excel/CSV node + rectangular-slab sheet ingestion
* :mod:`strap_detect`       — single-pad vs. strap screening
* :mod:`struds_std`         — minimal STAAD ``.STD`` writer for a slab model

Each module runs standalone (no repo imports) so it works before the rest of the
toolchain is wired.
"""
