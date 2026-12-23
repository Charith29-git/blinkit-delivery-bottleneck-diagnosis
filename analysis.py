from generate_data import build_dataset
data = build_dataset()


def day_part(hour):
    if hour <= 10:
        return "Morning"
    elif hour <= 15:
        return "Afternoon"
    elif hour <= 20:
        return "Evening"
    else:
        return "Late night"


def segment_stats(rows):
    n = len(rows)
    compliant = sum(1 for r in rows if r["delivery_minutes"] <= 10)
    compliance_pct = 100.0 * compliant / n
    mean_delivery = sum(r["delivery_minutes"] for r in rows) / n
    variance = sum((r["delivery_minutes"] - mean_delivery) ** 2 for r in rows) / n
    std_dev = variance ** 0.5
    freq = {}
    for r in rows:
        d = r["delivery_minutes"]
        freq[d] = freq.get(d, 0) + 1
    max_count = max(freq.values())
    mode = min(k for k, v in freq.items() if v == max_count)
    return (n, compliance_pct, mean_delivery, std_dev, mode)


def print_table(title, rows_with_keys):
    print("\n=== {} ===".format(title))
    print("{:<30} {:>7} {:>12} {:>10} {:>9} {:>6}".format(
        "Segment", "Orders", "Compliance %", "Mean min", "Std dev", "Mode"
    ))
    for key, rows in rows_with_keys:
        n, comp, mean_d, std_d, mode = segment_stats(rows)
        print("{:<30} {:>7} {:>12.1f} {:>10.2f} {:>9.2f} {:>6}".format(
            str(key), n, comp, mean_d, std_d, mode
        ))


# Task 1: Day parts
sample_hours = [6, 10, 11, 15, 16, 20, 21, 23]
print("Task 1 - Sample day parts:", [(h, day_part(h)) for h in sample_hours])
mismatches = 0
for o in data["orders"]:
    if o["day_part"] != day_part(o["order_hour"]):
        mismatches += 1
print("Task 1 - Stored day_part mismatches:", mismatches)

# Task 2: Look-ups and zero-order store
clusters_by_id = {c["cluster_id"]: c for c in data["clusters"]}
store_lookup = {}
for s in data["dark_stores"]:
    c = clusters_by_id[s["cluster_id"]]
    store_lookup[s["store_id"]] = (s["store_name"], c["cluster_name"], c["city"])

category_lookup = {c["category_id"]: c["category_name"] for c in data["categories"]}

stores_in_orders = set()
for o in data["orders"]:
    stores_in_orders.add(o["store_id"])

print("\nTask 2 - Stores with no orders:")
for s in data["dark_stores"]:
    if s["store_id"] not in stores_in_orders:
        print(" ", s["store_id"], s["store_name"])
print("Task 2 - Total orders loaded:", len(data["orders"]))

# Task 3: Overall stats & flag disagreement
overall = segment_stats(data["orders"])
print("\nTask 3 - All orders tuple (n, compliance_pct, mean_delivery, std_dev, mode):", overall)
flag_disagreements = 0
for o in data["orders"]:
    computed_flag = 1 if o["delivery_minutes"] <= 10 else 0
    if computed_flag != o["within_10_min"]:
        flag_disagreements += 1
print("Task 3 - Flag disagreements:", flag_disagreements)

# Task 4: Segment tables
by_hour = {}
by_cluster = {}
by_category = {}
by_day_part = {}
by_cell = {}

for o in data["orders"]:
    store_name, cluster_name, city = store_lookup[o["store_id"]]
    cat_name = category_lookup[o["category_id"]]
    by_hour.setdefault(o["order_hour"], []).append(o)
    by_cluster.setdefault(cluster_name, []).append(o)
    by_category.setdefault(cat_name, []).append(o)
    by_day_part.setdefault(o["day_part"], []).append(o)
    by_cell.setdefault((cluster_name, o["day_part"]), []).append(o)

print_table("By Hour", sorted(by_hour.items()))
qualifying_hours = [(h, segment_stats(rows)[1]) for h, rows in by_hour.items() if len(rows) >= 100]
lowest_hour = min(qualifying_hours, key=lambda x: x[1])
highest_hour = max(qualifying_hours, key=lambda x: x[1])
print("Lowest compliance hour (>=100 orders):", lowest_hour[0], "{:.1f}%".format(lowest_hour[1]))
print("Highest compliance hour (>=100 orders):", highest_hour[0], "{:.1f}%".format(highest_hour[1]))

print_table("By Cluster", sorted(by_cluster.items(), key=lambda x: segment_stats(x[1])[1]))
print_table("By Category", sorted(by_category.items(), key=lambda x: segment_stats(x[1])[1]))
print_table("By Day Part", sorted(by_day_part.items(), key=lambda x: segment_stats(x[1])[1]))

# Task 5: Cells and top 3 bottlenecks
print_table("All 32 Cells", sorted(by_cell.items()))
qualifying_cells = [(k, rows) for k, rows in by_cell.items() if len(rows) >= 100]
non_qualifying_cells = [(k, rows) for k, rows in by_cell.items() if len(rows) < 100]
print("Qualifying cells (>=100 orders):", len(qualifying_cells))

remaining = list(qualifying_cells)
bottlenecks = []
for rank in range(1, 4):
    best_idx = 0
    best_comp = segment_stats(remaining[0][1])[1]
    for i in range(1, len(remaining)):
        comp = segment_stats(remaining[i][1])[1]
        if comp < best_comp:
            best_comp = comp
            best_idx = i
    cell_key, cell_rows = remaining.pop(best_idx)
    late_count = 0
    for r in cell_rows:
        if r["delivery_minutes"] > 10:
            late_count += 1
    bottlenecks.append((rank, cell_key, cell_rows, late_count))
    n, comp, mean_d, std_d, mode = segment_stats(cell_rows)
    print("Rank {} bottleneck: {} | n={} | comp={:.1f}% | late={}".format(
        rank, cell_key, n, comp, late_count
    ))

lowest_non_qual = min(non_qualifying_cells, key=lambda x: segment_stats(x[1])[1])
print("Lowest non-qualifying cell: {} | n={} | comp={:.1f}%".format(
    lowest_non_qual[0], len(lowest_non_qual[1]), segment_stats(lowest_non_qual[1])[1]
))

# Task 7: Stage excesses and category-driven check
all_pick_mean = sum(o["pick_minutes"] for o in data["orders"]) / len(data["orders"])
all_ride_mean = sum(o["ride_minutes"] for o in data["orders"]) / len(data["orders"])
bottleneck_keys = {b[1] for b in bottlenecks}

print("\nTask 7 - Stage & Category Diagnostics:")
for rank, cell_key, cell_rows, _ in bottlenecks:
    cell_pick = sum(r["pick_minutes"] for r in cell_rows) / len(cell_rows)
    cell_ride = sum(r["ride_minutes"] for r in cell_rows) / len(cell_rows)
    pick_excess = cell_pick - all_pick_mean
    ride_excess = cell_ride - all_ride_mean
    if pick_excess >= 0.5 and pick_excess > ride_excess:
        stage = "picking"
    elif ride_excess >= 0.5 and ride_excess > pick_excess:
        stage = "riding"
    else:
        stage = "neither"
    cell_comp = segment_stats(cell_rows)[1]
    cat_groups = {}
    for r in cell_rows:
        cat_groups.setdefault(category_lookup[r["category_id"]], []).append(r)
    cat_driven = False
    print("Rank {} {} | pick={:.2f} (ex {:+.2f}) | ride={:.2f} (ex {:+.2f}) | stage={}".format(
        rank, cell_key, cell_pick, pick_excess, cell_ride, ride_excess, stage
    ))
    for cname, crows in sorted(cat_groups.items()):
        if len(crows) >= 20:
            c_comp = segment_stats(crows)[1]
            gap = cell_comp - c_comp
            is_driver = gap >= 20.0
            if is_driver:
                cat_driven = True
            other_rows = [r for r in cell_rows if category_lookup[r["category_id"]] != cname]
            c_pick = sum(r["pick_minutes"] for r in crows) / len(crows)
            o_pick = sum(r["pick_minutes"] for r in other_rows) / len(other_rows) if other_rows else 0.0
            print("   cat={} | n={} | comp={:.1f}% | gap={:.1f}pp | cat_pick={:.2f} | other_pick={:.2f}".format(
                cname, len(crows), c_comp, gap, c_pick, o_pick
            ))
    print("   category-driven:", "yes" if cat_driven else "no")

# Task 8: Decline outside the three bottleneck patterns
print("\nTask 8 - City Decline (Weeks 1-2 vs Weeks 7-8):")
for city in ["Mumbai", "Bengaluru"]:
    def stats_for(weeks, exclude_bot):
        rows = [
            o for o in data["orders"]
            if store_lookup[o["store_id"]][2] == city
            and o["order_week"] in weeks
            and (not exclude_bot or (store_lookup[o["store_id"]][1], o["day_part"]) not in bottleneck_keys)
        ]
        return len(rows), segment_stats(rows)[1]
    n12, c12 = stats_for({1, 2}, False)
    n78, c78 = stats_for({7, 8}, False)
    ne12, ce12 = stats_for({1, 2}, True)
    ne78, ce78 = stats_for({7, 8}, True)
    print("{}: ALL w1-2={}/{} ({:.1f}%), w7-8={}/{} ({:.1f}%), fall={:.1f}pp | EXCL w1-2={}/{} ({:.1f}%), w7-8={}/{} ({:.1f}%), fall={:.1f}pp".format(
        city, n12, n12, c12, n78, n78, c78, c12 - c78, ne12, ne12, ce12, ne78, ne78, ce78, ce12 - ce78
    ))
