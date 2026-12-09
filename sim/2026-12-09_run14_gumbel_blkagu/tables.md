# Run 14 tables (generated from the json files)

## Exact TV to softmax(z/T), full 151 936-row vocabulary, 16 real positions [meas]

| ROM design | entries | T = 1.0 mean | T = 1.0 worst | T = 0.7 mean | T = 0.7 worst |
|---|---|---|---|---|---|
| u12 | 4 096 | 5.94e-02 | 2.46e-01 | 1.05e-02 | 7.62e-02 |
| u16 | 65 536 | 1.71e-02 | 5.32e-02 | 2.66e-03 | 1.79e-02 |
| seg6 | 2 048 | 5.32e-05 | 1.60e-04 | 1.02e-04 | 2.99e-04 |
| seg8 | 8 192 | 1.01e-05 | 2.96e-05 | 1.63e-05 | 3.13e-05 |
| seg10 | 32 768 | 4.64e-06 | 1.08e-05 | 4.39e-06 | 7.81e-06 |

## Exact TV over the top-64 rows only (tv_exact.py) [meas]

| design | T | mean | worst |
|---|---|---|---|
| u8 | 1.0 | 1.19e-02 | 2.09e-02 |
| u8 | 0.7 | 9.81e-03 | 1.97e-02 |
| u12 | 1.0 | 2.13e-04 | 8.08e-04 |
| u12 | 0.7 | 5.30e-04 | 1.21e-03 |
| u16 | 1.0 | 2.20e-05 | 6.85e-05 |
| u16 | 0.7 | 2.85e-05 | 6.56e-05 |

## Coupled Monte-Carlo (gnu_quality.py), P(token != exact Gumbel-max token), 6 144 draws per T [meas]

| path | T = 1.0 | T = 0.7 |
|---|---|---|
| HW seg8 K32 | 0.0005 | 0.0003 |
| HW u12 F11 K32 | 0.0607 | 0.0148 |
| HW u16 F11 K128 | 0.0169 | 0.0037 |
| HW u16 F11 K32 | 0.0169 | 0.0037 |
| HW u16 F6 K32 | 0.0184 | 0.0042 |
| HW u16 F8 K32 | 0.0173 | 0.0037 |
| HW-vs-LUT seg8 K32 | 0.0000 | 0.0000 |
| HW-vs-LUT u12 F11 K32 | 0.0000 | 0.0000 |
| HW-vs-LUT u16 F11 K128 | 0.0000 | 0.0000 |
| HW-vs-LUT u16 F11 K32 | 0.0000 | 0.0000 |
| HW-vs-LUT u16 F6 K32 | 0.0000 | 0.0000 |
| HW-vs-LUT u16 F8 K32 | 0.0000 | 0.0000 |
| LUT seg6 | 0.0018 | 0.0010 |
| LUT seg8 | 0.0005 | 0.0003 |
| LUT u10 F11 | 0.0954 | 0.0246 |
| LUT u12 F11 | 0.0607 | 0.0148 |
| LUT u14 F11 | 0.0322 | 0.0080 |
| LUT u16 F11 | 0.0169 | 0.0037 |
| LUT u16 F6 | 0.0184 | 0.0042 |
| LUT u16 F8 | 0.0173 | 0.0037 |
| LUT u20 F11 | 0.0039 | 0.0005 |
| LUT u8 F11 | 0.1416 | 0.0451 |
