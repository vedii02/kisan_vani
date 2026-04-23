import os
from openai import OpenAI
from pinecone import Pinecone

# =============================
# CONFIG
# =============================

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "kisan-openai")

# Verify keys are set
if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY environment variable not set")
if not PINECONE_API_KEY:
    raise ValueError("PINECONE_API_KEY environment variable not set")

# =============================
# INIT CLIENTS
# =============================

client = OpenAI(api_key=OPENAI_API_KEY)
pc = Pinecone(api_key=PINECONE_API_KEY)
index = pc.Index(INDEX_NAME)


# =============================
# STEP 1: Embed Query
# =============================

def embed_query(query: str):
    response = client.embeddings.create(
        model="text-embedding-3-large",
        input=query
    )
    return response.data[0].embedding


# =============================
# STEP 2: Retrieve from Pinecone
# =============================

def retrieve_context(query: str, top_k: int = 10):
    query_vector = embed_query(query)

    results = index.query(
        vector=query_vector,
        top_k=top_k,
        include_metadata=True
    )

    contexts = []
    for match in results["matches"]:
        if "text" in match["metadata"]:
            contexts.append(match["metadata"]["text"])

    return "\n\n".join(contexts)


# =============================
# STEP 3: Generate Answer
# =============================

def generate_answer(query: str):
    context = retrieve_context(query)

    prompt = f"""
You are a helpful agricultural assistant.
Use the provided context to answer the question clearly.
If partial information is available, provide the best possible answer.
Only say "Answer not found in database" if context is completely unrelated.


Context:
{context}

Question:
{query}

Answer:
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You answer strictly from given context."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.5
    )

    return response.choices[0].message.content


# =============================
# RUN LOOP
# =============================

if __name__ == "__main__":
    while True:
        query = input("\nEnter your question: ")
        if query.lower() == "exit":
            break

        answer = generate_answer(query)
        print("\nAnswer:\n", answer)