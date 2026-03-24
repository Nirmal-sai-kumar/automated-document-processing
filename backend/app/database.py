import os
from pymongo import MongoClient
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get values from .env
MONGO_URI = os.getenv("MONGO_URI")
DB_NAME = os.getenv("DB_NAME")

# Create MongoDB connection
client = MongoClient(MONGO_URI)
db = client[DB_NAME]
collection = db["documents"]


def save_to_db(data):
    """
    Save document data into MongoDB
    """
    try:
        result = collection.insert_one(data)
        return str(result.inserted_id)
    except Exception as e:
        print("DB Error:", e)
        return "local-id"
