"""Search and reporting helpers for the Animal Shelter dashboard."""
import re

MAX_PAGE_SIZE = 50
SORT_FIELDS = {"name", "breed", "animal_type", "age_upon_outcome_in_weeks",
               "datetime", "sex_upon_outcome", "location_lat", "location_long"}
# These breed, sex, and age ranges come from the rescue categories.
RESCUE_RULES = {
    "water": {"breeds": ["Labrador Retriever Mix", "Chesapeake Bay Retriever", "Newfoundland"], "sex": "Intact Female", "min_weeks": 26, "max_weeks": 156},
    "mountain": {"breeds": ["German Shepherd", "Alaskan Malamute", "Old English Sheepdog", "Siberian Husky", "Rottweiler"], "sex": "Intact Male", "min_weeks": 26, "max_weeks": 156},
    "tracking": {"breeds": ["Doberman Pinscher", "German Shepherd", "Golden Retriever", "Bloodhound", "Rottweiler"], "sex": "Intact Male", "min_weeks": 20, "max_weeks": 300},
}

def rescue_query(category):
    rule = RESCUE_RULES.get(category)
    if rule is None:
        return {}
    # Escape the breed names before using them in a MongoDB regex.
    breeds = "|".join(re.escape(b) for b in rule["breeds"])
    return {"animal_type": {"$regex": "^Dog$", "$options": "i"},
            "breed": {"$regex": breeds, "$options": "i"},
            "sex_upon_outcome": rule["sex"],
            "age_upon_outcome_in_weeks": {"$gte": rule["min_weeks"], "$lte": rule["max_weeks"]}}

def _age(value, label):
    if value in (None, ""):
        return None
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a whole number.")
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a whole number.") from None
    if not (isinstance(value, float) and value.is_integer()) and str(value).strip() != str(parsed):
        raise ValueError(f"{label} must be a whole number.")
    if not 0 <= parsed <= 1500:
        raise ValueError(f"{label} must be between 0 and 1500 weeks.")
    return parsed

def build_query(category="reset", name="", animal_type="", sex="", min_age=None, max_age=None):
    # Only build queries from the choices the dashboard actually allows.
    if category not in (*RESCUE_RULES, "reset", None):
        raise ValueError("Choose an available rescue category.")
    query = rescue_query(category).copy()
    if name:
        if not isinstance(name, str) or len(name.strip()) > 80:
            raise ValueError("Search text needs to be under 80 characters.")
        query["name"] = {"$regex": re.escape(name.strip()), "$options": "i"}
    if animal_type:
        if animal_type not in ("Dog", "Cat", "Other"):
            raise ValueError("Choose one of the available animal types.")
        # Rescue searches still need to stay limited to dogs.
        if category in RESCUE_RULES and animal_type != "Dog":
            query["animal_type"] = {"$in": []}
        else:
            query["animal_type"] = animal_type if animal_type != "Other" else {"$nin": ["Dog", "Cat"]}
    if sex:
        if sex not in ("Intact Male", "Intact Female", "Neutered Male", "Spayed Female", "Unknown"):
            raise ValueError("Choose one of the available sex values.")
        if category in RESCUE_RULES and sex != RESCUE_RULES[category]["sex"]:
            query["sex_upon_outcome"] = {"$in": []}
        else:
            query["sex_upon_outcome"] = sex
    # Keep age input within the allowed range.
    low, high = _age(min_age, "Minimum age"), _age(max_age, "Maximum age")
    if low is not None and high is not None and low > high:
        raise ValueError("Minimum age cannot be higher than maximum age.")
    if low is not None or high is not None:
        current = query.get("age_upon_outcome_in_weeks", {})
        if low is not None:
            current["$gte"] = max(low, current.get("$gte", 0))
        if high is not None:
            current["$lte"] = min(high, current.get("$lte", 1500))
        query["age_upon_outcome_in_weeks"] = current
    return query

def paging(page, size, sort_field="name", direction="asc"):
    try:
        page, size = int(page), int(size)
    except (TypeError, ValueError):
        raise ValueError("Invalid page settings.") from None
    if page < 0 or not 1 <= size <= MAX_PAGE_SIZE:
        raise ValueError("Invalid page settings.")
    # Don't let the browser sort on random database fields.
    if sort_field not in SORT_FIELDS or direction not in ("asc", "desc"):
        raise ValueError("Unsupported sorting option.")
    # MongoDB does the paging. _id helps keep the order stable when values match.
    return {"skip": page * size, "limit": size,
            "sort": [(sort_field, 1 if direction == "asc" else -1), ("_id", 1)]}

def safe_rows(records):
    output = []
    for item in records:
        output.append({k: v if isinstance(v, (str, int, float, bool)) or v is None else str(v)
                       for k, v in item.items() if k != "_id"})
    return output

# Count matching breeds in MongoDB instead of only using the current page.
def summary_pipeline(query):
    return [{"$match": query}, {"$group": {"_id": "$breed", "count": {"$sum": 1}}},
            {"$sort": {"count": -1, "_id": 1}}]

def summarize(breed_rows):
    counts = [{"breed": str(row.get("_id") or "Unknown"), "count": int(row["count"])} for row in breed_rows]
    return {"total": sum(v["count"] for v in counts), "breed_counts": counts}
