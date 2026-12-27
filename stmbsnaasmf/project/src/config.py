from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLEAN = ROOT / "outputs" / "cleaned"
CODEBOOK = ROOT / "outputs" / "codebook"
PROJECT = ROOT / "project"
OUT = PROJECT / "outputs"
FIG = OUT / "figures"
TAB = OUT / "tables"
MODEL_DIR = OUT / "models"

FIES_ITEMS = ["q1", "q2", "q3", "q4", "q5", "q6", "q7", "q8"]
PART_A_FOOD = (11101, 12206)
PROVINCE = {1: "KP", 2: "Punjab", 3: "Sindh", 4: "Balochistan"}
REGION = {1: "Rural", 2: "Urban"}

FOOD_GROUPS = {
    "cereals_pulses": (11101, 11120),
    "meat": (11201, 11204),
    "fish": (11301, 11302),
    "dairy_eggs": (11401, 11410),
    "oils": (11501, 11506),
    "fruit": (11601, 11613),
    "vegetables": (11701, 11713),
    "sugar": (11801, 11810),
    "spices": (11901, 11912),
    "tea_drinks": (12101, 12206),
}

IMPROVED_WATER = {1, 2, 3, 4, 6, 8, 9, 10, 11, 13, 16, 18}
FLUSH_TOILET = {3, 4, 5}
SOLID_FUEL = {1, 6, 7, 8}


def ensure_dirs() -> None:
    for path in (FIG, TAB, MODEL_DIR):
        path.mkdir(parents=True, exist_ok=True)
