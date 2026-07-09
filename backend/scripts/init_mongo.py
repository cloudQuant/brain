from __future__ import annotations

import os

from pymongo import MongoClient

from app.infrastructure.mongodb.indexes import mongo_index_specs


def main() -> None:
    mongo_url = os.getenv("BRAINDAILY_MONGODB_URL", "mongodb://localhost:27017")
    database_name = os.getenv("BRAINDAILY_MONGODB_DATABASE", "braindaily")
    client = MongoClient(mongo_url)
    database = client[database_name]
    for collection_name, specs in mongo_index_specs().items():
        collection = database[collection_name]
        for spec in specs:
            options = {key: value for key, value in spec.items() if key not in {"keys"}}
            collection.create_index(spec["keys"], **options)
    client.close()


if __name__ == "__main__":
    main()
