
from pymongo import MongoClient
from app.core.config import settings

# Connect to both databases
local_client = MongoClient("mongodb://localhost:27017")
atlas_client = MongoClient(settings.MONGODB_URL)

local_db = local_client["expiry_discount_db"]
atlas_db = atlas_client[settings.MONGODB_DATABASE]

# Verify both connections
local_client.admin.command("ping")
atlas_client.admin.command("ping")

print("Both databases connected!")

# Copy only collections that are empty in Atlas
for name in local_db.list_collection_names():

    source = local_db[name]
    target = atlas_db[name]

    source_count = source.count_documents({})
    target_count = target.count_documents({})

    if source_count == 0:
        print(f"{name}: No local records. Skipping.")
        continue

    if target_count > 0:
        print(f"{name}: Atlas already has {target_count} records. Skipping.")
        continue

    documents = list(source.find({}))

    if documents:
        target.insert_many(documents)
        print(f"{name}: Migrated {len(documents)} records.")

print("\nMigration completed!")

# Verify migrated records
for name in atlas_db.list_collection_names():
    print(name, "=>", atlas_db[name].count_documents({}), "documents")

local_client.close()
atlas_client.close()
