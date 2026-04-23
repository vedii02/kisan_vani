import os
from pinecone import Pinecone, ServerlessSpec
from dotenv import load_dotenv

load_dotenv()

PINECONE_API_KEY = "pcsk_52FKK4_Pjj3D1oN7iahR5KJJewqMGWomxxK9JmkWKvoUgfU6K4dszTh1Y232h28wyBGVj4"
INDEX_NAME = "kisan-openai"   # 👈 new index name

pc = Pinecone(api_key=PINECONE_API_KEY)

# Delete if already exists (optional)
if INDEX_NAME in pc.list_indexes().names():
    pc.delete_index(INDEX_NAME)
    print("🗑 Old index deleted")

# Create new 3072 dimension index
pc.create_index(
    name=INDEX_NAME,
    dimension=3072,   # 🔥 IMPORTANT
    metric="cosine",
    spec=ServerlessSpec(
        cloud="aws",
        region="us-east-1"
    )
)

print("✅ New index created successfully!")