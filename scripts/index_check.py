"""Compare a shelter query with a collection scan and with the search index."""
import argparse
from pathlib import Path
import sys
from dotenv import load_dotenv
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from CRUD_Python_Module import AnimalShelter

FILTER = {"animal_type": "Dog", "sex_upon_outcome": "Intact Female",
          "age_upon_outcome_in_weeks": {"$gte": 26, "$lte": 156}}
INDEX_NAME = "animal_filters_idx"

def summary(plan):
    stats = plan.get("executionStats", {})
    return {"nReturned": stats.get("nReturned"),
            "totalDocsExamined": stats.get("totalDocsExamined"),
            "totalKeysExamined": stats.get("totalKeysExamined"),
            "executionTimeMillis": stats.get("executionTimeMillis")}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--create-indexes", action="store_true")
    args = parser.parse_args()
    shelter = AnimalShelter()
    shelter.client.admin.command("ping")
    if args.create_indexes:
        print("Created/checked indexes:", shelter.create_search_indexes())
    # Use the same filter with and without the index so the comparison is fair.
    baseline = shelter.collection.find(FILTER).hint([("$natural", 1)]).explain()
    print("Collection scan:", summary(baseline))
    if INDEX_NAME not in shelter.collection.index_information():
        print("Index not found. Run again with --create-indexes to compare.")
        return
    indexed = shelter.collection.find(FILTER).hint(INDEX_NAME).explain()
    print("Indexed query:", summary(indexed))
    print("Compare documents examined, keys examined, and time. Results depend on the dataset.")

if __name__ == "__main__":
    main()
