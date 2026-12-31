**Lift (lift a cube), repeat with everything drawn anew but the 200 demonstrations.**

Perfect timing: **96.8 %** of the tries solved (242 of 250; 5 models, the weakest 94 %, the best 100 %). Error on kept-out rows 0.1557.

**way 1: the object's readings against the robot's**

| Timing of the training set | Error | Solved | Loss against perfect, points | Models worse / better / equal | Loss against the steadier yardstick | Error on kept-out rows, perfect timing | The same, rows timed like the training set |
|---|---|---|---|---|---|---|---|
| fixed, readings older | 20 ms | 97.6 % | -0.8 ± 1.0 | 1 / 2 / 2 | -0.1 ± 0.6 | 0.1577 | 0.1562 |
| fixed, readings older | 50 ms | 94.4 % | +2.4 ± 1.0 | 4 / 0 / 1 | +3.1 ± 0.7 **shown** | 0.1632 | 0.1554 |
| fixed, readings older | 100 ms | 65.6 % | +31.2 ± 4.5 **shown** | 5 / 0 / 0 | +31.9 ± 4.6 **shown** | 0.1826 | 0.1537 |
| fixed, readings from after the command | 20 ms | 94.4 % | +2.4 ± 1.5 | 3 / 1 / 1 | +3.1 ± 1.3 | 0.1552 | 0.1550 |
| fixed, readings from after the command | 50 ms | 80.4 % | +16.4 ± 4.1 | 5 / 0 / 0 | +17.1 ± 3.9 | 0.1622 | 0.1507 |
| fixed, readings from after the command | 100 ms | 8.0 % | +88.8 ± 5.0 **shown** | 5 / 0 / 0 | +89.5 ± 4.6 **shown** | 0.2078 | 0.1419 |
| unknown, differs per demonstration | 20 ms | 97.6 % | -0.8 ± 0.5 | 0 / 2 / 3 | -0.1 ± 0.6 | 0.1555 | 0.1557 |
| unknown, differs per demonstration | 50 ms | 98.4 % | -1.6 ± 0.7 | 0 / 3 / 2 | -0.9 ± 0.6 | 0.1566 | 0.1561 |
| unknown, differs per demonstration | 100 ms | 97.2 % | -0.4 ± 0.4 | 0 / 1 / 4 | +0.3 ± 0.5 | 0.1555 | 0.1545 |
| known and corrected to 1 ms | 20 ms | 97.6 % | -0.8 ± 0.5 | 0 / 2 / 3 | -0.1 ± 0.6 | 0.1558 | 0.1558 |
| known and corrected to 1 ms | 50 ms | 98.8 % | -2.0 ± 0.6 | 0 / 4 / 1 | -1.5 ± 0.4 | 0.1559 | 0.1559 |
| known and corrected to 1 ms | 100 ms | 97.2 % | -0.4 ± 1.0 | 2 / 3 / 0 | +0.3 ± 0.6 | 0.1557 | 0.1557 |

**way 2: all readings against the command**

| Timing of the training set | Error | Solved | Loss against perfect, points | Models worse / better / equal | Loss against the steadier yardstick | Error on kept-out rows, perfect timing | The same, rows timed like the training set |
|---|---|---|---|---|---|---|---|
| fixed, readings older | 20 ms | 98.0 % | -1.2 ± 0.8 | 0 / 2 / 3 | -0.5 ± 0.8 | 0.1633 | 0.1629 |
| fixed, readings older | 50 ms | 98.8 % | -2.0 ± 1.1 | 1 / 4 / 0 | -1.3 ± 0.6 | 0.1780 | 0.1711 |
| fixed, readings older | 100 ms | 96.4 % | +0.4 ± 1.5 | 3 / 2 / 0 | +1.1 ± 1.0 | 0.2068 | 0.1813 |
| fixed, readings from after the command | 20 ms | 94.0 % | +2.8 ± 1.0 | 4 / 0 / 1 | +3.5 ± 0.6 **shown** | 0.1518 | 0.1475 |
| fixed, readings from after the command | 50 ms | 75.6 % | +21.2 ± 2.1 **shown** | 5 / 0 / 0 | +21.9 ± 1.9 **shown** | 0.1549 | 0.1310 |
| fixed, readings from after the command | 100 ms | 34.8 % | +62.0 ± 3.0 **shown** | 5 / 0 / 0 | +62.7 ± 3.1 **shown** | 0.1824 | 0.1023 |
| unknown, differs per demonstration | 20 ms | 96.0 % | +0.8 ± 1.0 | 2 / 1 / 2 | +1.5 ± 0.8 | 0.1547 | 0.1561 |
| unknown, differs per demonstration | 50 ms | 96.4 % | +0.4 ± 0.4 | 1 / 0 / 4 | +1.1 ± 0.5 | 0.1580 | 0.1573 |
| unknown, differs per demonstration | 100 ms | 93.2 % | +3.6 ± 1.9 | 4 / 1 / 0 | +4.3 ± 1.8 | 0.1567 | 0.1544 |
| known and corrected to 1 ms | 20 ms | 97.2 % | -0.4 ± 0.7 | 1 / 2 / 2 | +0.3 ± 0.8 | 0.1557 | 0.1558 |
| known and corrected to 1 ms | 50 ms | 98.4 % | -1.6 ± 1.2 | 1 / 3 / 1 | -1.1 ± 0.7 | 0.1558 | 0.1557 |
| known and corrected to 1 ms | 100 ms | 96.4 % | +0.4 ± 0.7 | 2 / 1 / 2 | +1.3 ± 0.5 | 0.1557 | 0.1557 |

