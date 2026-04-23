"""
Ingest PDF documents into Pinecone (3072 dim - OpenAI)
"""

import os
from pathlib import Path
from dotenv import load_dotenv
import pdfplumber
from tqdm import tqdm

from pinecone import Pinecone
from openai import OpenAI
from langchain_text_splitters import RecursiveCharacterTextSplitter


# ===================== LOAD ENV =====================

load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
INDEX_NAME = "kisan-openai"

# ===================== INIT CLIENTS =====================

pc = Pinecone(api_key=PINECONE_API_KEY)
index = pc.Index(INDEX_NAME)

openai_client = OpenAI(api_key=OPENAI_API_KEY)

print("✅ Pinecone Connected")
print("✅ OpenAI Connected")


# ===================== EMBEDDING FUNCTION =====================

def embed_text(text: str):
    response = openai_client.embeddings.create(
        model="text-embedding-3-large",
        input=text
    )
    return response.data[0].embedding


# ===================== INGEST FUNCTION =====================

def ingest_pdf(file_path: str):

    print(f"📄 Processing: {file_path}")

    text = ""

    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"

    if not text.strip():
        print("❌ No text found")
        return

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=150
    )

    chunks = splitter.split_text(text)

    vectors = []

    for i, chunk in enumerate(tqdm(chunks)):
        embedding = embed_text(chunk)

        vectors.append({
            "id": f"{Path(file_path).stem}_{i}",
            "values": embedding,
            "metadata": {"text": chunk}
        })

    if vectors:
        index.upsert(vectors)
        print(f"✅ Indexed {len(vectors)} chunks")
    else:
        print("⚠ No chunks indexed")


# ===================== MAIN =====================

if __name__ == "__main__":

    pdf_path = Path("/home/dell/vedi/kisan-ai/backend/app/uploads/pdfs/soyabean.pdf")

    print("Checking path:", pdf_path)
    print("Exists?", pdf_path.exists())

    if pdf_path.exists():
        ingest_pdf(str(pdf_path))
        print("🎉 Ingestion Complete")
    else:
        print("❌ File not found!")