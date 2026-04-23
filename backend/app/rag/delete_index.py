from pinecone import Pinecone
import os
from dotenv import load_dotenv

load_dotenv()
PINECONE_API_KEY = "pcsk_52FKK4_Pjj3D1oN7iahR5KJJewqMGWomxxK9JmkWKvoUgfU6K4dszTh1Y232h28wyBGVj4"

pc = Pinecone(api_key=PINECONE_API_KEY)

INDEX_NAME = "kisan-openai"
print(pc.list_indexes().names())
# if INDEX_NAME in pc.list_indexes().names():
#     pc.delete_index(INDEX_NAME)
#     print("✅ Index deleted successfully")
# else:
#     print("❌ Index not found")