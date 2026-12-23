import random

# All data below is synthetic (computer-generated with a fixed seed). The brand
# is only the setting for the exercise; no figure is a real company figure.

SEED = 20261228
WEEKS = 8
BASE_ORDERS_PER_WEEK = 560  # week w gets about BASE * (1 + 0.03 * (w - 1)) orders

CLUSTERS = [
    (1, "Andheri-Bandra West", "Mumbai"),
    (2, "South Mumbai", "Mumbai"),
    (3, "Navi Mumbai", "Mumbai"),
    (4, "Thane-Mulund", "Mumbai"),
    (5, "Koramangala-HSR", "Bengaluru"),
    (6, "Whitefield-Marathahalli", "Bengaluru"),
    (7, "Indiranagar-CBD", "Bengaluru"),
    (8, "Electronic City-Bannerghatta", "Bengaluru"),
]

# store_id, store_name, cluster_id, pickers_on_shift, relative order volume
STORES = [
    (1, "Andheri West DS-1", 1, 4, 1.2),
    (2, "Bandra West DS-2", 1, 5, 1.4),
    (3, "Colaba DS-3", 2, 6, 1.0),
    (4, "Worli DS-4", 2, 7, 1.2),
    (5, "Vashi DS-5", 3, 6, 1.1),
    (6, "Nerul DS-6", 3, 5, 0.9),
    (7, "Thane West DS-7", 4, 5, 0.8),
    (8, "Mulund DS-8", 4, 4, 0.7),
    (9, "Koramangala DS-9", 5, 6, 1.5),
    (10, "HSR Layout DS-10", 5, 5, 1.3),
    (11, "Whitefield DS-11", 6, 5, 1.1),
    (12, "Marathahalli DS-12", 6, 4, 1.2),
    (13, "Indiranagar DS-13", 7, 7, 1.3),
    (14, "MG Road DS-14", 7, 6, 1.1),
    (15, "Electronic City DS-15", 8, 5, 0.9),
    (16, "Bannerghatta DS-16", 8, 4, 0.7),
    (17, "Thane East Pilot DS-17", 4, 5, 0.0),
]

CATEGORIES = [
    (1, "Fresh Produce"),
    (2, "Dairy and Eggs"),
    (3, "Snacks and Beverages"),
    (4, "Staples and Grains"),
    (5, "Personal Care"),
    (6, "Home and Cleaning"),
]

CATEGORY_WEIGHTS = [1.6, 1.3, 1.5, 1.1, 0.7, 0.8]
VALUE_RANGE_INR = {1: (150, 450), 2: (90, 300), 3: (120, 600), 4: (250, 900), 5: (200, 800), 6: (180, 700)}
CATEGORY_PICK_EXTRA = {1: 0.1, 2: 0.0, 3: 0.0, 4: 0.2, 5: 0.0, 6: 0.1}
CLUSTER_RIDE_EXTRA = {1: 0.2, 2: -0.3, 3: 0.2, 4: 0.1, 5: 0.0, 6: 0.3, 7: -0.2, 8: 0.2}

HOURS = list(range(6, 24))  # the stores take orders from 06:00 to 23:59
HOUR_WEIGHTS = [1, 2, 5, 6, 4, 4, 6, 6, 4, 3, 4, 5, 7, 9, 8, 5, 3, 2]


def day_part_of(hour):
    if hour <= 10:
        return "Morning"
    elif hour <= 15:
        return "Afternoon"
    elif hour <= 20:
        return "Evening"
    else:
        return "Late night"


def build_dataset():
    rng = random.Random(SEED)
    cluster_of = {s[0]: s[2] for s in STORES}
    pickers_of = {s[0]: s[3] for s in STORES}
    store_ids = [s[0] for s in STORES]
    store_weights = [s[4] for s in STORES]
    category_ids = [c[0] for c in CATEGORIES]
    orders = []
    order_id = 0
    for week in range(1, WEEKS + 1):
        n_week = int(BASE_ORDERS_PER_WEEK * (1 + 0.03 * (week - 1)))
        for _ in range(n_week):
            order_id += 1
            store_id = rng.choices(store_ids, weights=store_weights, k=1)[0]
            hour = rng.choices(HOURS, weights=HOUR_WEIGHTS, k=1)[0]
            cluster_id = cluster_of[store_id]
            weights = list(CATEGORY_WEIGHTS)
            if cluster_id == 5 and 11 <= hour <= 15:
                weights[0] = weights[0] * 2.0
            category_id = rng.choices(category_ids, weights=weights, k=1)[0]

            pick_mean = 3.0 + 0.15 * (6 - pickers_of[store_id]) + CATEGORY_PICK_EXTRA[category_id]
            pick_mean += 0.12 * (week - 1)
            ride_mean = 5.2 + CLUSTER_RIDE_EXTRA[cluster_id]

            if cluster_id == 1 and 16 <= hour <= 20:
                pick_mean += 2.5 + 0.35 * (week - 1)
            if cluster_id == 6 and 8 <= hour <= 10:
                ride_mean += 2.4 + 0.3 * (week - 1)
            if cluster_id == 5 and 11 <= hour <= 15 and category_id == 1:
                pick_mean += 4.0
            if cluster_id == 4 and hour >= 21:
                ride_mean += 3.5

            pick = max(1, round(rng.gauss(pick_mean, 0.9)))
            ride = max(2, round(rng.gauss(ride_mean, 1.3)))
            lo, hi = VALUE_RANGE_INR[category_id]
            orders.append({
                "order_id": order_id,
                "store_id": store_id,
                "category_id": category_id,
                "order_week": week,
                "order_hour": hour,
                "day_part": day_part_of(hour),
                "pick_minutes": pick,
                "ride_minutes": ride,
                "delivery_minutes": pick + ride,
                "within_10_min": 1 if pick + ride <= 10 else 0,
                "order_value_inr": rng.randint(lo, hi),
            })
    return {
        "clusters": [{"cluster_id": c[0], "cluster_name": c[1], "city": c[2]} for c in CLUSTERS],
        "dark_stores": [{"store_id": s[0], "store_name": s[1], "cluster_id": s[2], "pickers_on_shift": s[3]} for s in STORES],
        "categories": [{"category_id": c[0], "category_name": c[1]} for c in CATEGORIES],
        "orders": orders,
    }


def sql_value(v):
    if isinstance(v, str):
        return "'" + v + "'"
    return str(v)


def write_load_sql(path="load_data.sql", batch_size=500):
    data = build_dataset()
    with open(path, "w") as f:
        for table in ["clusters", "dark_stores", "categories", "orders"]:
            rows = data[table]
            columns = list(rows[0].keys())
            for start in range(0, len(rows), batch_size):
                chunk = rows[start:start + batch_size]
                f.write("INSERT INTO " + table + " (" + ", ".join(columns) + ") VALUES\n")
                lines = []
                for row in chunk:
                    lines.append("(" + ", ".join(sql_value(row[c]) for c in columns) + ")")
                f.write(",\n".join(lines) + ";\n\n")
    return {t: len(data[t]) for t in data}


if __name__ == "__main__":
    print(write_load_sql())
