### 1) Execution Time per Mode

| ID   | Mode        |
| ---- | ----------- |
| 848  | Sequential  |
| 1292 | Multi-core  |
| 1522 | Distributed |
### 2) Speedup and Efficiency (distributed)

| ID   | Workers |
| ---- | ------- |
| 2348 | 3       |
| 3269 | 6       |
| 3611 | 9       |
| 4506 | 14      |
| 5427 | 19      |
| 6334 | 24      |
| 7081 | 29      |
| 7895 | 32      |
| 8823 | 35      |
| 9359 | 38      |
### 3) Effect of chunk size (multicore)

| ID    | chunk size |
| ----- | ---------- |
| 10073 | 50         |
| 10748 | 100        |
| 11024 | 500        |
| 11904 | 1000       |
| 12671 | 5000       |
| 13382 | 10000      |
| 14227 | 15000      |
| 14542 | 20000      |
| 14734 | 25000      |
| 15593 | 50000      |
| 16099 | 5          |
| 16761 | 10         |
### 4) Worker timeline (distributed)

| ID    | data      | chunk size | workers |
| ----- | --------- | ---------- | ------- |
| 644   | 500_000   | 10000      | 5       | 
<!-- | 17689 | 100_000_0 | 10000      | 5       |  -->

<!-- (17689 was too big and wasn't pushed, saved for later) -->
