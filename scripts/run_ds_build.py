"""Thin launcher — run from repo root: python scripts/run_ds_build.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ds.build_all import main
main()
