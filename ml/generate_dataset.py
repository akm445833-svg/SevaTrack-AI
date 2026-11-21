"""Generate the India-wide synthetic demonstration dataset for SevaTrack AI.

Every record produced here is SIMULATED. The generator models plausible facility
behaviour (seasonality, maintenance, complaints) so that the ML pipeline has a
realistic signal to learn from. No row represents actual government data.
"""
from __future__ import annotations

import math
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.constants import (  # noqa: E402
    COMPLAINT_CATEGORIES,
    DATA_SOURCE_SYNTHETIC,
    FACILITY_TYPES,
    MAINTENANCE_TYPES,
)

SEED = 42
FACILITY_COUNT = 520
HISTORY_DAYS = 180
END_DATE = date.today() - timedelta(days=1)
START_DATE = END_DATE - timedelta(days=HISTORY_DAYS - 1)

OUT_DIR = ROOT / "ml" / "data" / "raw"

# (state, district, city, latitude, longitude)
REGIONS: list[tuple[str, str, str, float, float]] = [
    ("Andhra Pradesh", "Visakhapatnam", "Visakhapatnam", 17.6868, 83.2185),
    ("Andhra Pradesh", "Krishna", "Vijayawada", 16.5062, 80.6480),
    ("Andhra Pradesh", "Guntur", "Guntur", 16.3067, 80.4365),
    ("Andhra Pradesh", "Tirupati", "Tirupati", 13.6288, 79.4192),
    ("Arunachal Pradesh", "Papum Pare", "Itanagar", 27.0844, 93.6053),
    ("Assam", "Kamrup Metropolitan", "Guwahati", 26.1445, 91.7362),
    ("Assam", "Dibrugarh", "Dibrugarh", 27.4728, 94.9120),
    ("Assam", "Cachar", "Silchar", 24.8333, 92.7789),
    ("Bihar", "Patna", "Patna", 25.5941, 85.1376),
    ("Bihar", "Gaya", "Gaya", 24.7955, 85.0002),
    ("Bihar", "Bhagalpur", "Bhagalpur", 25.2425, 86.9842),
    ("Chhattisgarh", "Raipur", "Raipur", 21.2514, 81.6296),
    ("Chhattisgarh", "Bilaspur", "Bilaspur", 22.0797, 82.1409),
    ("Delhi", "New Delhi", "New Delhi", 28.6139, 77.2090),
    ("Delhi", "South West Delhi", "Dwarka", 28.5921, 77.0460),
    ("Delhi", "North West Delhi", "Rohini", 28.7495, 77.0565),
    ("Goa", "North Goa", "Panaji", 15.4909, 73.8278),
    ("Goa", "South Goa", "Margao", 15.2832, 73.9862),
    ("Gujarat", "Ahmedabad", "Ahmedabad", 23.0225, 72.5714),
    ("Gujarat", "Surat", "Surat", 21.1702, 72.8311),
    ("Gujarat", "Vadodara", "Vadodara", 22.3072, 73.1812),
    ("Gujarat", "Rajkot", "Rajkot", 22.3039, 70.8022),
    ("Haryana", "Gurugram", "Gurugram", 28.4595, 77.0266),
    ("Haryana", "Faridabad", "Faridabad", 28.4089, 77.3178),
    ("Haryana", "Panipat", "Panipat", 29.3909, 76.9635),
    ("Himachal Pradesh", "Shimla", "Shimla", 31.1048, 77.1734),
    ("Himachal Pradesh", "Kangra", "Dharamshala", 32.2190, 76.3234),
    ("Jammu and Kashmir", "Srinagar", "Srinagar", 34.0837, 74.7973),
    ("Jammu and Kashmir", "Jammu", "Jammu", 32.7266, 74.8570),
    ("Jharkhand", "Ranchi", "Ranchi", 23.3441, 85.3096),
    ("Jharkhand", "East Singhbhum", "Jamshedpur", 22.8046, 86.2029),
    ("Jharkhand", "Dhanbad", "Dhanbad", 23.7957, 86.4304),
    ("Karnataka", "Bengaluru Urban", "Bengaluru", 12.9716, 77.5946),
    ("Karnataka", "Mysuru", "Mysuru", 12.2958, 76.6394),
    ("Karnataka", "Dakshina Kannada", "Mangaluru", 12.9141, 74.8560),
    ("Karnataka", "Dharwad", "Hubballi", 15.3647, 75.1240),
    ("Kerala", "Thiruvananthapuram", "Thiruvananthapuram", 8.5241, 76.9366),
    ("Kerala", "Ernakulam", "Kochi", 9.9312, 76.2673),
    ("Kerala", "Kozhikode", "Kozhikode", 11.2588, 75.7804),
    ("Madhya Pradesh", "Bhopal", "Bhopal", 23.2599, 77.4126),
    ("Madhya Pradesh", "Indore", "Indore", 22.7196, 75.8577),
    ("Madhya Pradesh", "Jabalpur", "Jabalpur", 23.1815, 79.9864),
    ("Madhya Pradesh", "Gwalior", "Gwalior", 26.2183, 78.1828),
    ("Maharashtra", "Mumbai City", "Mumbai", 19.0760, 72.8777),
    ("Maharashtra", "Pune", "Pune", 18.5204, 73.8567),
    ("Maharashtra", "Nagpur", "Nagpur", 21.1458, 79.0882),
    ("Maharashtra", "Nashik", "Nashik", 19.9975, 73.7898),
    ("Maharashtra", "Chhatrapati Sambhajinagar", "Aurangabad", 19.8762, 75.3433),
    ("Odisha", "Khordha", "Bhubaneswar", 20.2961, 85.8245),
    ("Odisha", "Cuttack", "Cuttack", 20.4625, 85.8830),
    ("Odisha", "Sundargarh", "Rourkela", 22.2604, 84.8536),
    ("Punjab", "Ludhiana", "Ludhiana", 30.9010, 75.8573),
    ("Punjab", "Amritsar", "Amritsar", 31.6340, 74.8723),
    ("Punjab", "Jalandhar", "Jalandhar", 31.3260, 75.5762),
    ("Rajasthan", "Jaipur", "Jaipur", 26.9124, 75.7873),
    ("Rajasthan", "Jodhpur", "Jodhpur", 26.2389, 73.0243),
    ("Rajasthan", "Udaipur", "Udaipur", 24.5854, 73.7125),
    ("Rajasthan", "Kota", "Kota", 25.2138, 75.8648),
    ("Tamil Nadu", "Chennai", "Chennai", 13.0827, 80.2707),
    ("Tamil Nadu", "Coimbatore", "Coimbatore", 11.0168, 76.9558),
    ("Tamil Nadu", "Madurai", "Madurai", 9.9252, 78.1198),
    ("Tamil Nadu", "Tiruchirappalli", "Tiruchirappalli", 10.7905, 78.7047),
    ("Telangana", "Hyderabad", "Hyderabad", 17.3850, 78.4867),
    ("Telangana", "Warangal", "Warangal", 17.9689, 79.5941),
    ("Telangana", "Nizamabad", "Nizamabad", 18.6725, 78.0941),
    ("Uttar Pradesh", "Lucknow", "Lucknow", 26.8467, 80.9462),
    ("Uttar Pradesh", "Kanpur Nagar", "Kanpur", 26.4499, 80.3319),
    ("Uttar Pradesh", "Varanasi", "Varanasi", 25.3176, 82.9739),
    ("Uttar Pradesh", "Agra", "Agra", 27.1767, 78.0081),
    ("Uttar Pradesh", "Gautam Buddh Nagar", "Noida", 28.5355, 77.3910),
    ("Uttarakhand", "Dehradun", "Dehradun", 30.3165, 78.0322),
    ("Uttarakhand", "Haridwar", "Haridwar", 29.9457, 78.1642),
    ("West Bengal", "Kolkata", "Kolkata", 22.5726, 88.3639),
    ("West Bengal", "Howrah", "Howrah", 22.5958, 88.2636),
    ("West Bengal", "Darjeeling", "Siliguri", 26.7271, 88.3953),
    ("West Bengal", "Paschim Bardhaman", "Durgapur", 23.5204, 87.3119),
    ("Puducherry", "Puducherry", "Puducherry", 11.9416, 79.8083),
]

TYPE_QUALITY_OFFSET = {
    "Government Hospital": 0.07,
    "Government Clinic": 0.02,
    "Public Toilet": -0.11,
    "Drinking Water Facility": -0.05,
    "Government School": 0.03,
    "Bus Station": -0.03,
    "Railway Facility": 0.0,
    "Public Parking": -0.02,
    "Community Shelter": -0.07,
    "Other Public Infrastructure": -0.03,
}

TYPE_UTILIZATION = {
    "Government Hospital": 0.74,
    "Government Clinic": 0.55,
    "Public Toilet": 0.60,
    "Drinking Water Facility": 0.50,
    "Government School": 0.67,
    "Bus Station": 0.62,
    "Railway Facility": 0.66,
    "Public Parking": 0.51,
    "Community Shelter": 0.42,
    "Other Public Infrastructure": 0.45,
}

TYPE_CAPACITY = {
    "Government Hospital": (120, 900),
    "Government Clinic": (20, 120),
    "Public Toilet": (10, 60),
    "Drinking Water Facility": (5, 40),
    "Government School": (200, 1400),
    "Bus Station": (100, 800),
    "Railway Facility": (150, 1200),
    "Public Parking": (40, 400),
    "Community Shelter": (50, 300),
    "Other Public Infrastructure": (10, 200),
}

TYPE_HOURS = {
    "Government Hospital": "24x7",
    "Government Clinic": "08:00-20:00",
    "Public Toilet": "06:00-22:00",
    "Drinking Water Facility": "05:00-23:00",
    "Government School": "08:00-16:00",
    "Bus Station": "24x7",
    "Railway Facility": "24x7",
    "Public Parking": "24x7",
    "Community Shelter": "24x7",
    "Other Public Infrastructure": "09:00-18:00",
}

TYPE_NAME_TEMPLATE = {
    "Government Hospital": "{city} District Government Hospital",
    "Government Clinic": "{city} Urban Primary Health Centre",
    "Public Toilet": "{city} Municipal Public Toilet Complex",
    "Drinking Water Facility": "{city} Jal Jeevan Water Kiosk",
    "Government School": "{city} Government Higher Secondary School",
    "Bus Station": "{city} State Bus Stand",
    "Railway Facility": "{city} Railway Passenger Facility",
    "Public Parking": "{city} Municipal Parking Complex",
    "Community Shelter": "{city} Community Rain Shelter",
    "Other Public Infrastructure": "{city} Public Service Centre",
}

TYPE_COMPLAINT_WEIGHTS = {
    "cleanliness": {"Public Toilet": 3, "Government Hospital": 2, "Bus Station": 2, "Railway Facility": 2},
    "water_supply": {"Drinking Water Facility": 4, "Government Hospital": 2, "Government School": 2},
    "electricity": {"Government School": 2, "Community Shelter": 2, "Public Parking": 2},
    "staff_behavior": {"Government Hospital": 2, "Government Clinic": 2},
    "infrastructure_damage": {"Community Shelter": 3, "Other Public Infrastructure": 2},
    "safety": {"Community Shelter": 2, "Public Parking": 2, "Public Toilet": 2},
    "accessibility": {"Government Hospital": 2, "Bus Station": 2},
    "other": {},
}


def _season_factor(day: date) -> float:
    month = day.month
    if month in (6, 7, 8, 9):
        return -0.045
    if month in (11, 12, 1):
        return 0.012
    return 0.0


def _weekday_utilization_factor(facility_type: str, weekday: int) -> float:
    weekend = weekday >= 5
    if facility_type == "Government School":
        return 0.55 if weekend else 1.0
    if facility_type == "Government Clinic":
        return 0.75 if weekend else 1.0
    if facility_type in ("Bus Station", "Railway Facility", "Public Parking", "Community Shelter"):
        return 1.08 if weekend else 1.0
    if facility_type in ("Public Toilet", "Drinking Water Facility"):
        return 1.04 if weekend else 1.0
    return 0.95 if weekend else 1.0


def _build_facilities(rng: np.random.Generator) -> pd.DataFrame:
    type_pool = [t for t in FACILITY_TYPES for _ in range(FACILITY_COUNT // len(FACILITY_TYPES))]
    while len(type_pool) < FACILITY_COUNT:
        type_pool.append(FACILITY_TYPES[len(type_pool) % len(FACILITY_TYPES)])
    rng.shuffle(type_pool)

    rows = []
    per_region_counter: dict[tuple[str, str], int] = {}
    for idx in range(FACILITY_COUNT):
        state, district, city, lat, lon = REGIONS[idx % len(REGIONS)]
        ftype = type_pool[idx]
        key = (city, ftype)
        seq = per_region_counter.get(key, 0) + 1
        per_region_counter[key] = seq
        base_name = TYPE_NAME_TEMPLATE[ftype].format(city=city)
        name = base_name if seq == 1 else f"{base_name} {seq}"

        lat_jitter = rng.normal(0, 0.045)
        lon_jitter = rng.normal(0, 0.045)
        cap_low, cap_high = TYPE_CAPACITY[ftype]
        capacity = int(rng.integers(cap_low, cap_high + 1))

        base_quality = float(rng.beta(5.5, 2.2))
        quality = float(
            np.clip(base_quality + TYPE_QUALITY_OFFSET[ftype] + rng.normal(0, 0.06), 0.32, 0.985)
        )

        rows.append(
            {
                "facility_name": name,
                "facility_type": ftype,
                "state": state,
                "district": district,
                "city": city,
                "address": f"{rng.choice(['Sector', 'Ward'])} {int(rng.integers(1, 40))}, {city}, {district}, {state}",
                "latitude": round(lat + float(lat_jitter), 6),
                "longitude": round(lon + float(lon_jitter), 6),
                "operating_hours": TYPE_HOURS[ftype],
                "total_capacity": capacity,
                "_quality": quality,
            }
        )
    frame = pd.DataFrame(rows)
    frame.insert(0, "facility_id", range(1, len(frame) + 1))
    return frame


def _simulate_operational(
    facility: pd.Series, rng: np.random.Generator
) -> list[dict]:
    ftype = facility["facility_type"]
    quality = float(facility["_quality"])
    base_util = TYPE_UTILIZATION[ftype]
    records = []
    for offset in range(HISTORY_DAYS):
        day = START_DATE + timedelta(days=offset)
        seasonal = _season_factor(day)
        day_factor = rng.normal(0, 0.015)
        weekday_factor = _weekday_utilization_factor(ftype, day.weekday())

        p_operational = float(np.clip(quality + seasonal + day_factor, 0.2, 0.995))
        if rng.random() > p_operational:
            downtime = float(np.clip(rng.normal((1.0 - p_operational) * 22 + 2.5, 3.0), 1.5, 24.0))
            status = "down" if downtime >= 12 else "partial"
        else:
            downtime = 0.0 if rng.random() < 0.9 else float(rng.uniform(0.1, 0.9))
            status = "operational"

        utilization = base_util * weekday_factor * (1.0 + seasonal * 2)
        utilization += rng.normal(0, 0.08)
        if status == "down":
            utilization *= 0.15
        elif status == "partial":
            utilization *= 0.6
        utilization = float(np.clip(utilization, 0.02, 0.99))

        if rng.random() < 0.012:
            continue  # simulate occasional missing telemetry

        records.append(
            {
                "facility_id": int(facility["facility_id"]),
                "recorded_at": day.isoformat(),
                "operational_status": status,
                "uptime_hours": round(24.0 - downtime, 2),
                "downtime_hours": round(downtime, 2),
                "utilization_rate": round(utilization, 4),
                "data_source": DATA_SOURCE_SYNTHETIC,
                "is_synthetic": True,
            }
        )
    return records


def _simulate_maintenance(facility: pd.Series, rng: np.random.Generator) -> list[dict]:
    quality = float(facility["_quality"])
    rows = []
    day = START_DATE + timedelta(days=int(rng.integers(0, 25)))
    mean_interval = 22 + 45 * quality
    while day <= END_DATE:
        if rng.random() < (1 - quality) * 0.55:
            mtype = rng.choice(["corrective", "emergency_repair"], p=[0.7, 0.3])
        else:
            mtype = rng.choice(MAINTENANCE_TYPES, p=[0.3, 0.3, 0.18, 0.08, 0.14])
        if mtype in ("emergency_repair", "corrective"):
            downtime = float(np.clip(rng.normal(6 if mtype == "corrective" else 12, 3), 2, 36))
        elif mtype == "preventive":
            downtime = float(np.clip(rng.normal(3, 1.5), 0.5, 8))
        elif mtype == "routine_inspection":
            downtime = float(np.clip(rng.normal(1, 0.8), 0, 3))
        else:
            downtime = float(np.clip(rng.normal(0.5, 0.4), 0, 2))

        roll = rng.random()
        if roll < 0.08:
            status = "overdue"
        elif roll < 0.16:
            status = "scheduled"
        else:
            status = "completed"
        rows.append(
            {
                "facility_id": int(facility["facility_id"]),
                "maintenance_date": day.isoformat(),
                "maintenance_type": str(mtype),
                "downtime_duration": round(downtime, 2),
                "maintenance_status": status,
                "is_synthetic": True,
            }
        )
        day += timedelta(days=int(max(12, rng.normal(mean_interval, 6))))

    return rows


def _simulate_complaints(facility: pd.Series, rng: np.random.Generator) -> list[dict]:
    ftype = facility["facility_type"]
    quality = float(facility["_quality"])
    seasonal_categories = ("water_supply", "cleanliness", "infrastructure_damage")
    rows = []
    base_rate = 0.02 + (1 - quality) * 0.11
    for offset in range(HISTORY_DAYS):
        day = START_DATE + timedelta(days=offset)
        seasonal = 1.35 if day.month in (6, 7, 8, 9) else 1.0
        rate = base_rate * seasonal
        count = int(rng.poisson(rate))
        for _ in range(count):
            weights = []
            for category in COMPLAINT_CATEGORIES:
                weight = 1.0 + TYPE_COMPLAINT_WEIGHTS.get(category, {}).get(ftype, 0)
                if category in seasonal_categories and day.month in (6, 7, 8, 9):
                    weight += 1.0
                weights.append(weight)
            weights_arr = np.array(weights, dtype=float)
            category = str(rng.choice(COMPLAINT_CATEGORIES, p=weights_arr / weights_arr.sum()))

            roll = rng.random()
            if roll < 0.8:
                status = "resolved"
                hours = float(
                    np.clip(rng.lognormal(math.log(24 + (1 - quality) * 90), 0.6), 1, 480)
                )
                resolution_time = round(hours, 2)
            elif roll < 0.92:
                status = "in_progress"
                resolution_time = None
            else:
                status = "pending"
                resolution_time = None

            rows.append(
                {
                    "facility_id": int(facility["facility_id"]),
                    "complaint_date": day.isoformat(),
                    "complaint_category": category,
                    "resolution_status": status,
                    "resolution_time": resolution_time,
                    "is_synthetic": True,
                }
            )
    return rows


def main() -> None:
    rng = np.random.default_rng(SEED)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    facilities = _build_facilities(rng)

    op_rows: list[dict] = []
    maint_rows: list[dict] = []
    complaint_rows: list[dict] = []
    for _, facility in facilities.iterrows():
        op_rows.extend(_simulate_operational(facility, rng))
        maint_rows.extend(_simulate_maintenance(facility, rng))
        complaint_rows.extend(_simulate_complaints(facility, rng))

    ops = pd.DataFrame(op_rows)
    maint = pd.DataFrame(maint_rows)
    complaints = pd.DataFrame(complaint_rows)

    fac_out = facilities.drop(columns=["_quality"])
    fac_out.to_csv(OUT_DIR / "facilities.csv", index=False)
    ops.to_csv(OUT_DIR / "operational_records.csv", index=False)
    maint.to_csv(OUT_DIR / "maintenance_records.csv", index=False)
    complaints.to_csv(OUT_DIR / "complaints.csv", index=False)

    metadata = {
        "disclaimer": (
            "All records in this dataset are synthetically generated for demonstration "
            "and academic purposes. They do not represent real government facilities or "
            "live operational status."
        ),
        "seed": SEED,
        "generated_at": pd.Timestamp.utcnow().isoformat(),
        "date_range": [START_DATE.isoformat(), END_DATE.isoformat()],
        "facilities": len(fac_out),
        "states": int(fac_out["state"].nunique()),
        "districts": int(fac_out["district"].nunique()),
        "operational_records": len(ops),
        "maintenance_records": len(maint),
        "complaints": len(complaints),
        "synthetic_ratio": 1.0,
    }
    pd.Series(metadata).to_json(OUT_DIR / "metadata.json", indent=2)

    print("SevaTrack AI synthetic dataset generated")
    print(f"  facilities            : {len(fac_out)}")
    print(f"  states / districts    : {fac_out['state'].nunique()} / {fac_out['district'].nunique()}")
    print(f"  operational records   : {len(ops):,}")
    print(f"  maintenance records   : {len(maint):,}")
    print(f"  complaints            : {len(complaints):,}")
    print(f"  date range            : {START_DATE} -> {END_DATE}")
    print(f"  output directory      : {OUT_DIR}")


if __name__ == "__main__":
    main()
