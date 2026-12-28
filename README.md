# Crane Pad Checker

Screens outrigger loads, timber mats, ground bearing and trench setback for six pipe rack lifts.
All crane, soil and site data are ASSUMED. This is not an approved lift plan.

## Run
    python3 test.py
    python3 run.py

## Method
1. Leg loads: rigid-base statics, every degree of each swing.
2. Mat spread: cantilever strip, limited by timber bending and shear.
3. Allowable bearing: dry value reduced for shallow water (simplified assumption).
4. Trench: mat edge setback >= ratio x trench depth.
5. Mat selection: smallest timber volume giving PASS.

## Limitations
No crane capacity chart, ground slope, wind, mat deflection, punching into layered soil or
slope stability of the trench. Weights, centres of gravity, strengths and ratios must be
replaced with manufacturer, supplier and site data.
