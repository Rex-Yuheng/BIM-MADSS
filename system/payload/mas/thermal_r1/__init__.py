"""Experimental thermal (U-value) feature of BIM-MAS V2.1.

Built-in lambda / Ug values for the 22 sub-components (original value first, else a conservative
DIN 4108-4 / ISO 10456 supplement), the GEG/DIN 4108-4/ISO 6946 U-value method, GEG limits and an
optional maximum-U constraint for component optimization. Read-only: it never writes the project store
and never changes the ENV, ECO or LCC results.
"""
