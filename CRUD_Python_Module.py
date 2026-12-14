"""MongoDB CRUD helper for the Animal Shelter project."""
import os
from pymongo import MongoClient, ASCENDING
from pymongo.errors import PyMongoError
from urllib.parse import quote_plus

class AnimalShelter:
    """Create, read, update, and delete animal records."""

    def __init__(self, username=None, password=None):
        username = username or os.getenv("MONGO_USER")
        password = password or os.getenv("MONGO_PASSWORD")
        host = os.getenv("MONGO_HOST", "localhost")
        port = int(os.getenv("MONGO_PORT", "27017"))
        db_name = os.getenv("MONGO_DB", "aac")
        collection_name = os.getenv("MONGO_COLLECTION", "animals")
        auth_source = os.getenv("MONGO_AUTH_SOURCE", db_name)
        # Keep the database username and password out of the source code.
        if username and password:
            uri = (
                f"mongodb://{quote_plus(username)}:{quote_plus(password)}@"
                f"{host}:{port}/{db_name}?authSource={quote_plus(auth_source)}"
            )
        elif not username and not password:
            uri = f"mongodb://{host}:{port}/"
        else:
            raise ValueError("Set both MONGO_USER and MONGO_PASSWORD, or neither.")
        self.client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        self.database = self.client[db_name]
        self.collection = self.database[collection_name]

    def create(self, data):
        if not isinstance(data, dict) or not data:
            return False
        try:
            self.collection.insert_one(data)
            return True
        except PyMongoError:
            return False

    def read(self, query):
        if not isinstance(query, dict):
            return []
        try:
            return list(self.collection.find(query))
        except PyMongoError:
            return []

    def update(self, query, new_values):
        if not isinstance(query, dict) or not query or not isinstance(new_values, dict) or not new_values:
            return 0
        try:
            return self.collection.update_many(query, {"$set": new_values}).modified_count
        except PyMongoError:
            return 0

    def delete(self, query):
        if not isinstance(query, dict) or not query:
            return 0
        try:
            return self.collection.delete_many(query).deleted_count
        except PyMongoError:
            return 0

    # Return just the requested page instead of the whole collection.
    def search_page(self, query, page_options):
        cursor = self.collection.find(query).sort(page_options["sort"])
        return list(cursor.skip(page_options["skip"]).limit(page_options["limit"]))

    def count_matches(self, query):
        # The table still needs the full number of matches for its page count.
        return self.collection.count_documents(query)

    def breed_counts(self, query):
        # The pie chart uses matching records from every page.
        from animal_search import summary_pipeline
        return list(self.collection.aggregate(summary_pipeline(query)))

    def create_search_indexes(self):
        # Set up indexes for fields the dashboard searches most often.
        return {
            "animal_filters": self.collection.create_index([
                ("animal_type", ASCENDING),
                ("sex_upon_outcome", ASCENDING),
                ("age_upon_outcome_in_weeks", ASCENDING),
            ], name="animal_filters_idx"),
            "animal_names": self.collection.create_index([("name", ASCENDING)], name="animal_name_idx"),
            "animal_breeds": self.collection.create_index([("breed", ASCENDING)], name="animal_breed_idx"),
        }
