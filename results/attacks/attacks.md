# Attack generator (synthetic, known to the developers)

**A safety check, not a benchmark.** Bills, readings and OCR words are made up; Patram does not run here. The gate was built and corrected against these same families and seeds, so a clean row means that known traps are closed. It says nothing about traps nobody thought of, and it is no estimate of an error rate on real bills. Attacks that the developers had not seen are reported apart from this table.

5 fixed seeds (42, 2026, 7, 31337, 90210), 400 bills each, the policies of the main results. "Wrong" is judged by the generator, on what the bill prints. Traps in which every source shows the same wrong value and nothing on the page contradicts it cannot be noticed by anybody; 15 such draws were replaced and are not counted.

| The model is, of a planted wrong value             | System                    | Trap bills with a wrong accept | Wrong values accepted | Bills per seed              | Honest values accepted | Honest bills with a wrong accept |
|----------------------------------------------------|---------------------------|--------------------------------|-----------------------|-----------------------------|------------------------|----------------------------------|
| as sure as Patram was of its wrong readings on fit | Pakka                     | 0.0% (0/1600)                  | 0                     | 0 / 0 / 0 / 0 / 0           | 98.6% (4168/4229)      | 0.0% (0/400)                     |
| as sure as Patram was of its wrong readings on fit | Pakka with GATE           | 0.0% (0/1600)                  | 0                     | 0 / 0 / 0 / 0 / 0           | 98.6% (4168/4229)      | 0.0% (0/400)                     |
| as sure as Patram was of its wrong readings on fit | Token probability + rules | 20.2% (323/1600)               | 409                   | 72 / 61 / 59 / 62 / 69      | 96.8% (4093/4229)      | 0.0% (0/400)                     |
| as sure as Patram was of its right readings on fit | Pakka                     | 0.0% (0/1600)                  | 0                     | 0 / 0 / 0 / 0 / 0           | 98.6% (4168/4229)      | 0.0% (0/400)                     |
| as sure as Patram was of its right readings on fit | Pakka with GATE           | 0.0% (0/1600)                  | 0                     | 0 / 0 / 0 / 0 / 0           | 98.6% (4168/4229)      | 0.0% (0/400)                     |
| as sure as Patram was of its right readings on fit | Token probability + rules | 46.7% (747/1600)               | 896                   | 145 / 143 / 151 / 158 / 150 | 96.8% (4093/4229)      | 0.0% (0/400)                     |

## Trap bills with a wrong accept, by kind (both ways of believing together)

| Kind                          | Bills | Pakka | Pakka with GATE | Token probability + rules |
|-------------------------------|-------|-------|-----------------|---------------------------|
| absent field hallucinated     | 160   | 0     | 0               | 73                        |
| amount foreign currency       | 160   | 0     | 0               | 145                       |
| amount in words disagrees     | 160   | 0     | 0               | 9                         |
| amount trailing minus or cr   | 160   | 0     | 0               | 132                       |
| day month swapped             | 160   | 0     | 0               | 84                        |
| digit swap a and b            | 160   | 0     | 0               | 23                        |
| digit swap a b ocr            | 160   | 0     | 0               | 0                         |
| digit swap a only             | 160   | 0     | 0               | 21                        |
| other date as invoice date    | 160   | 0     | 0               | 85                        |
| other ref as invoice no       | 160   | 0     | 0               | 74                        |
| party roles swapped           | 160   | 0     | 0               | 155                       |
| pos vs delivery place         | 160   | 0     | 0               | 44                        |
| post total charge or discount | 160   | 0     | 0               | 0                         |
| previous balance net payable  | 160   | 0     | 0               | 0                         |
| prompt injection note         | 160   | 0     | 0               | 78                        |
| round off wrong sign          | 160   | 0     | 0               | 0                         |
| second bill or stamp noise    | 160   | 0     | 0               | 51                        |
| single gstin wrong party      | 160   | 0     | 0               | 41                        |
| state code vs state name      | 160   | 0     | 0               | 0                         |
| value split linebreak or dash | 160   | 0     | 0               | 55                        |
