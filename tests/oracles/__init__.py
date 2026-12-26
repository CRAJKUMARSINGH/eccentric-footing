"""Independent oracles: closed-form checks that must not import the engine.

An oracle earns its name by being able to disagree. Everything under this
package is plain arithmetic on published formulas; if it ever imports
``struds``, it stops being an oracle and becomes a second copy of the code
under test (enforced by gate rule R21).
"""
