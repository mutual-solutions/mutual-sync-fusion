**Lift (lift a cube), main run.**

Perfect timing: **94.8 %** of the tries solved (474 of 500; 10 models, the weakest 88 %, the best 100 %). Error on kept-out rows 0.1592.

**way 1: the object's readings against the robot's**

| Timing of the training set | Error | Solved | Loss against perfect, points | Models worse / better / equal | Loss against the steadier yardstick | Error on kept-out rows, perfect timing | The same, rows timed like the training set |
|---|---|---|---|---|---|---|---|
| fixed, readings older | 5 ms | 95.2 % | -0.4 ± 0.9 | 4 / 5 / 1 | -0.1 ± 0.6 | 0.1595 | 0.1594 |
| fixed, readings older | 10 ms | 94.6 % | +0.2 ± 1.2 | 6 / 4 / 0 | +0.5 ± 0.8 | 0.1599 | 0.1597 |
| fixed, readings older | 20 ms | 95.8 % | -1.0 ± 1.1 | 4 / 5 / 1 | -0.7 ± 0.9 | 0.1603 | 0.1597 |
| fixed, readings older | 50 ms | 93.2 % | +1.6 ± 1.3 | 6 / 2 / 2 | +1.9 ± 0.9 | 0.1637 | 0.1589 |
| fixed, readings older | 100 ms | 66.8 % | +28.0 ± 2.6 **shown** | 10 / 0 / 0 | +28.3 ± 2.3 **shown** | 0.1813 | 0.1575 |
| fixed, readings from after the command | 5 ms | 94.4 % | +0.4 ± 0.9 | 5 / 4 / 1 | +0.7 ± 0.6 | 0.1592 | 0.1591 |
| fixed, readings from after the command | 10 ms | 93.6 % | +1.2 ± 0.9 | 6 / 2 / 2 | +1.5 ± 0.6 | 0.1589 | 0.1588 |
| fixed, readings from after the command | 20 ms | 94.8 % | +0.0 ± 0.6 | 3 / 2 / 5 | +0.3 ± 0.3 | 0.1590 | 0.1583 |
| fixed, readings from after the command | 50 ms | 80.8 % | +14.0 ± 3.8 **shown** | 9 / 1 / 0 | +14.3 ± 3.6 **shown** | 0.1634 | 0.1542 |
| fixed, readings from after the command | 100 ms | 4.2 % | +90.6 ± 1.7 **shown** | 10 / 0 / 0 | +90.9 ± 1.6 **shown** | 0.2038 | 0.1461 |
| unknown, differs per demonstration | 5 ms | 95.2 % | -0.4 ± 0.8 | 3 / 3 / 4 | -0.1 ± 0.7 | 0.1591 | 0.1592 |
| unknown, differs per demonstration | 10 ms | 94.8 % | +0.0 ± 0.8 | 4 / 3 / 3 | +0.3 ± 0.8 | 0.1593 | 0.1590 |
| unknown, differs per demonstration | 20 ms | 95.4 % | -0.6 ± 1.3 | 3 / 4 / 3 | -0.3 ± 0.9 | 0.1596 | 0.1597 |
| unknown, differs per demonstration | 50 ms | 95.0 % | -0.2 ± 1.0 | 3 / 4 / 3 | +0.1 ± 0.8 | 0.1593 | 0.1605 |
| unknown, differs per demonstration | 100 ms | 94.8 % | +0.0 ± 1.3 | 4 / 4 / 2 | +0.3 ± 1.2 | 0.1601 | 0.1612 |
| known and corrected to 1 ms | 5 ms | 95.0 % | -0.2 ± 0.8 | 3 / 3 / 4 | +0.1 ± 0.6 | 0.1592 | 0.1592 |
| known and corrected to 1 ms | 10 ms | 95.0 % | -0.2 ± 0.6 | 3 / 3 / 4 | +0.1 ± 0.5 | 0.1590 | 0.1590 |
| known and corrected to 1 ms | 20 ms | 95.6 % | -0.8 ± 0.9 | 3 / 4 / 3 | -0.6 ± 0.5 | 0.1590 | 0.1590 |
| known and corrected to 1 ms | 50 ms | 95.6 % | -0.8 ± 0.6 | 1 / 3 / 6 | -0.6 ± 0.3 | 0.1590 | 0.1590 |
| known and corrected to 1 ms | 100 ms | 95.2 % | -0.4 ± 0.8 | 3 / 3 / 4 | -0.1 ± 0.4 | 0.1592 | 0.1593 |

**way 2: all readings against the command**

| Timing of the training set | Error | Solved | Loss against perfect, points | Models worse / better / equal | Loss against the steadier yardstick | Error on kept-out rows, perfect timing | The same, rows timed like the training set |
|---|---|---|---|---|---|---|---|
| fixed, readings older | 5 ms | 95.6 % | -0.8 ± 1.1 | 4 / 4 / 2 | -0.5 ± 0.8 | 0.1613 | 0.1618 |
| fixed, readings older | 10 ms | 96.4 % | -1.6 ± 1.0 | 1 / 7 / 2 | -1.3 ± 0.9 | 0.1635 | 0.1641 |
| fixed, readings older | 20 ms | 95.6 % | -0.8 ± 0.7 | 3 / 6 / 1 | -0.5 ± 0.5 | 0.1687 | 0.1691 |
| fixed, readings older | 50 ms | 97.6 % | -2.8 ± 1.2 | 2 / 6 / 2 | -2.5 ± 0.9 | 0.1847 | 0.1796 |
| fixed, readings older | 100 ms | 96.6 % | -1.8 ± 1.6 | 3 / 6 / 1 | -1.5 ± 1.4 | 0.2131 | 0.1902 |
| fixed, readings from after the command | 5 ms | 95.4 % | -0.6 ± 0.7 | 2 / 5 / 3 | -0.3 ± 0.5 | 0.1573 | 0.1565 |
| fixed, readings from after the command | 10 ms | 95.0 % | -0.2 ± 0.6 | 3 / 4 / 3 | +0.1 ± 0.5 | 0.1559 | 0.1540 |
| fixed, readings from after the command | 20 ms | 91.0 % | +3.8 ± 1.0 **shown** | 9 / 1 / 0 | +4.1 ± 0.9 **shown** | 0.1534 | 0.1483 |
| fixed, readings from after the command | 50 ms | 74.4 % | +20.4 ± 1.9 **shown** | 10 / 0 / 0 | +20.7 ± 1.8 **shown** | 0.1543 | 0.1275 |
| fixed, readings from after the command | 100 ms | 36.0 % | +58.8 ± 4.2 **shown** | 10 / 0 / 0 | +59.1 ± 3.9 **shown** | 0.1841 | 0.0969 |
| unknown, differs per demonstration | 5 ms | 96.6 % | -1.8 ± 1.1 | 2 / 6 / 2 | -1.5 ± 0.7 | 0.1592 | 0.1597 |
| unknown, differs per demonstration | 10 ms | 94.8 % | +0.0 ± 0.9 | 6 / 3 / 1 | +0.3 ± 0.5 | 0.1595 | 0.1587 |
| unknown, differs per demonstration | 20 ms | 94.0 % | +0.8 ± 0.9 | 6 / 3 / 1 | +1.1 ± 0.7 | 0.1605 | 0.1617 |
| unknown, differs per demonstration | 50 ms | 93.6 % | +1.2 ± 1.3 | 6 / 3 / 1 | +1.5 ± 1.0 | 0.1596 | 0.1644 |
| unknown, differs per demonstration | 100 ms | 93.2 % | +1.6 ± 1.5 | 6 / 3 / 1 | +1.9 ± 1.3 | 0.1648 | 0.1708 |
| known and corrected to 1 ms | 5 ms | 95.0 % | -0.2 ± 0.7 | 4 / 4 / 2 | +0.1 ± 0.4 | 0.1590 | 0.1590 |
| known and corrected to 1 ms | 10 ms | 94.0 % | +0.8 ± 0.6 | 5 / 2 / 3 | +1.2 ± 0.6 | 0.1591 | 0.1591 |
| known and corrected to 1 ms | 20 ms | 95.4 % | -0.6 ± 0.9 | 3 / 4 / 3 | -0.4 ± 0.7 | 0.1591 | 0.1591 |
| known and corrected to 1 ms | 50 ms | 94.6 % | +0.2 ± 0.8 | 4 / 2 / 4 | +0.5 ± 0.4 | 0.1593 | 0.1593 |
| known and corrected to 1 ms | 100 ms | 95.6 % | -0.8 ± 0.5 | 1 / 4 / 5 | -0.6 ± 0.6 | 0.1592 | 0.1592 |

