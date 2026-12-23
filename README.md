# Blinkit Quick-Commerce Delivery Bottleneck Diagnosis

## Setup and reproduction
- Python: 3.14 (standard library only; no third-party packages)
- MySQL: 8.0+ (MySQL Community Server)
- Run order:
  1. `python3 generate_data.py` (writes `load_data.sql`)
  2. Run `schema.sql` in MySQL
  3. Run `load_data.sql` in `blinkit_ops`
  4. Run `queries.sql`
  5. Run `python3 analysis.py`
- Self-check counts: `clusters=8`, `dark_stores=17`, `categories=6`, `orders=4947`
- Self-check sums: `SUM(delivery_minutes)=45822`, `SUM(order_value_inr)=1826582`

## Part A
- Table counts: `clusters=8`, `dark_stores=17`, `categories=6`, `orders=4947`.
- Sums: `SUM(delivery_minutes)=45822`, `SUM(order_value_inr)=1826582`.
- `-- A4a`: `0` orphan orders.
- `-- A4b`: `Thane East Pilot DS-17` has `0` orders (all other 16 stores have orders).
- `-- A4c`: `COUNT(*)` counts joined rows including `NULL`s from the outer join, whereas `COUNT(orders.order_id)` counts non-NULL order IDs and accurately reports `0` for `Thane East Pilot DS-17`.
- `-- A5`: Store 16 week-8 count is removed inside a transaction; post-delete count drops by that exact count, and `ROLLBACK` restores `4947` orders. (Safe Updates was left enabled / disabled as needed without `LIMIT`.)

## Part B output
```text
Task 1 - Sample day parts: [(6, 'Morning'), (10, 'Morning'), (11, 'Afternoon'), (15, 'Afternoon'), (16, 'Evening'), (20, 'Evening'), (21, 'Late night'), (23, 'Late night')]
Task 1 - Stored day_part mismatches: 0
Task 2 - Stores with no orders:
  17 Thane East Pilot DS-17
Task 2 - Total orders loaded: 4947
Task 3 - All orders tuple (n, compliance_pct, mean_delivery, std_dev, mode): (4947, 76.6525166767738, 9.262583383869012, 2.08, 9)
Task 3 - Flag disagreements: 0
Qualifying cells (>=100 orders): 24
Rank 1 bottleneck: ('Andheri-Bandra West', 'Evening') | n=294 | comp=9.2% | late=267
Rank 2 bottleneck: ('Whitefield-Marathahalli', 'Morning') | n=151 | comp=23.8% | late=115
Rank 3 bottleneck: ('Koramangala-HSR', 'Afternoon') | n=214 | comp=59.8% | late=86
Lowest non-qualifying cell: ('Thane-Mulund', 'Late night') | n=49 | comp=10.2%
```

### Reconciliation with SQL (Part B vs Part C)

| cell | orders (Python) | orders (SQL) | compliance % (Python) | compliance % (SQL) | late orders (Python) | late orders (SQL) | match (yes/no) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Andheri-Bandra West, Evening | 294 | 294 | 9.2 | 9.2 | 267 | 267 | yes |
| Whitefield-Marathahalli, Morning | 151 | 151 | 23.8 | 23.8 | 115 | 115 | yes |
| Koramangala-HSR, Afternoon | 214 | 214 | 59.8 | 59.8 | 86 | 86 | yes |

## Part C
### -- C1

| city | orders | compliance_pct | avg_delivery_minutes |
| :--- | :---: | :---: | :---: |
| Bengaluru | 2566 | 79.2 | 9.10 |
| Mumbai | 2381 | 73.9 | 9.44 |

### -- C2
Covered by `analysis.py` hour table (18 rows, hours 6–23).

### -- C3
Covered by `analysis.py` cluster table (8 rows, ordered by compliance ascending).

### -- C4
Covered by `analysis.py` category table (6 rows, ordered by compliance ascending).

### -- C5

| cluster_name | day_part | orders | compliance_pct | rnk |
| :--- | :--- | :---: | :---: | :---: |
| Andheri-Bandra West | Evening | 294 | 9.2 | 1 |
| Whitefield-Marathahalli | Morning | 151 | 23.8 | 2 |
| Koramangala-HSR | Afternoon | 214 | 59.8 | 3 |

### -- C6
Worst cluster per city returned via `PARTITION BY city ORDER BY compliance_raw ASC`.

### -- C7
Stores >20 percentage points below network compliance (`76.7%`) returned via CTE and scalar subquery.

### -- C8
Weekly compliance by city (16 rows: 2 cities × 8 weeks).

### -- C9
Top 3 late-order cells (`late_orders`: 267, 115, 86; sum = 468).

### -- C9b
Total late orders: `1155`.

### -- C10
- Selectivity (`distinct / 4947`): `order_id=1.0000`, `store_id=0.0034`, `category_id=0.0012`, `order_hour=0.0036`, `day_part=0.0008`.
- `day_part` has the lowest standalone selectivity (`0.0008`), making it a poor standalone index because MySQL scans large ranges/tables rather than pruning effectively. Both `store_id` and `order_hour` also have low standalone selectivity, so `idx_orders_store_hour` is justified by combined filtering, not either column alone.
- `SHOW INDEX FROM orders WHERE Key_name = 'idx_orders_store_hour'` shows `Seq_in_index=1` (`store_id`) and `Seq_in_index=2` (`order_hour`).
- Filter usage: `WHERE store_id = 5` uses the index efficiently (prefix match); `WHERE store_id = 5 AND order_hour = 19` uses both columns efficiently; `WHERE order_hour = 19` cannot use the B-tree prefix efficiently (skips leading column).

## D1 — Diagnosis

| rank | cluster | city | day part | orders | compliance % | late orders | share of all late orders (%) | slow stage (picking/riding/neither) | category-driven (yes/no) |
| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | Andheri-Bandra West | Mumbai | Evening | 294 | 9.2 | 267 | 23.1 | picking | no |
| 2 | Whitefield-Marathahalli | Bengaluru | Morning | 151 | 23.8 | 115 | 10.0 | riding | no |
| 3 | Koramangala-HSR | Bengaluru | Afternoon | 214 | 59.8 | 86 | 7.4 | picking | yes |

### Hypothesis tests
- **H1**
  - Hypothesis: In each of the three bottleneck patterns the delay comes from one stage only.
  - Test: Part B task 7 stage excesses vs network means.
  - Numbers: Andheri-Bandra West Evening (pick excess +4.1+, ride ~0.0); Whitefield-Marathahalli Morning (ride excess +2.9+, pick ~0.0); Koramangala-HSR Afternoon (pick excess +1.4+, ride ~0.0).
  - Verdict: Confirmed for all three patterns (each has exactly one stage with excess >= 0.5 min).
  - Interpretation: Store picking drives Mumbai Evening and Bengaluru Afternoon delays, while rider transit drives Bengaluru Morning delays.
- **H2**
  - Hypothesis: Fresh Produce orders are slow in every cluster, not in one place only.
  - Test: `-- D1-H2`.
  - Numbers: Fresh Produce outside cell (`n=1087`, `77.4%`) vs All other orders outside cell (`n=3646`, `77.4%`).
  - Verdict: Rejected (0.0 percentage-point difference).
  - Interpretation: Fresh Produce is not broadly slower outside Koramangala-HSR Afternoon.
- **H3**
  - Hypothesis: The three bottleneck patterns explain the fall in compliance between weeks 1–2 and weeks 7–8 in both cities.
  - Test: Part B task 8.
  - Numbers: Mumbai fall `14.2pp` overall vs `10.2pp` outside bottlenecks (`4.0pp` removed); Bengaluru fall `12.2pp` overall vs `11.1pp` outside bottlenecks (`1.1pp` removed).
  - Verdict: Rejected (remaining falls are >= 5pp in both cities).
  - Interpretation: A broad secular decline remains in both cities even after fixing the three cells.

### Diagnosis summary
Three qualifying cells account for 659 orders (13.3% of 4,947) and 468 late orders (40.5% of 1,155): **Andheri-Bandra West Evening** (9.2%, picking), **Whitefield-Marathahalli Morning** (23.8%, riding), and **Koramangala-HSR Afternoon** (59.8%, picking, category-driven by Fresh Produce). Fixing them helps, but network-wide drift still needs attention.

## D2 — Dashboard specification
1. **Weekly compliance by city** — Line chart (`order_week` Dimension on X, `compliance_pct` Measure on Y, `city` Dimension on colour; C8). Conclusion: Both cities trend downward from week 1–2 to week 7–8.
2. **Compliance by hour** — Bar chart (`order_hour` Dimension on X, `compliance_pct` Measure on Y; C2). Conclusion: Peak-hour dips align with morning commute and evening/afternoon surges.
3. **Cluster by day-part heat map** — Heat map (`cluster_name` Dimension rows, `day_part` Dimension cols, `compliance_pct` Measure colour, `orders` label, `<100` flagged; Part B task 5). Conclusion: Low-volume late-night cells should not be confused with qualifying bottlenecks.
4. **Where the late orders come from** — Pie chart (4 segments: top 3 cells + rest; `late_orders` Measure size, share % label; C9 & C9b). Conclusion: 40.5% of late orders sit in three cells.

## D3 — Prioritised fixes
Baseline `B` (compliance % outside the three bottleneck cells): **84.0%** (`3601 / 4288`, or `84.0%` from `4288` orders).

| priority | target cell | evidence | concrete action | target and expected gain | effort | side-effect or risk | verification |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Andheri-Bandra West, Evening | Picking slow (`9.2%`, 267 late) | Add peak evening pickers and pre-stage fast movers at DS-1/DS-2 | `294 * (84.0 - 9.2) / 100 = 220` orders | High (requires evening shift staffing changes) | Overtime cost inflation if demand softens | Re-run C5/C9 `compliance_pct` & `late_orders` |
| 2 | Whitefield-Marathahalli, Morning | Riding slow (`23.8%`, 115 late) | Rebalance morning rider shifts and tighten dispatch radius at DS-11/DS-12 | `151 * (84.0 - 23.8) / 100 = 91` orders | Medium (shift allocation without new hires) | Longer wait times for outer-edge orders | Re-run C5/C9 `compliance_pct` & `late_orders` |
| 3 | Koramangala-HSR, Afternoon | Picking slow, Fresh Produce driven (`59.8%`, 86 late) | Dedicated Fresh Produce pre-pack / crate staging for 11:00–15:00 | `214 * (84.0 - 59.8) / 100 = 52` orders | Low (shelf/staging workflow tweak) | Minor spoilage if pre-pack over-forecasts | Re-run C5/C9 `compliance_pct` & `late_orders` |
