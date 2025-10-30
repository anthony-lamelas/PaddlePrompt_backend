import os
import sys
import logging
from pathlib import Path
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
import openai
import tiktoken
from typing import List, Dict

# Add parent directory to path to import from src
sys.path.append(str(Path(__file__).parent.parent))

from src.config.globals import (
    PINECONE_INDEX_NAME,
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSION,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('reembedding.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def chunk_text_by_tokens(text: str, chunk_size: int = 1500, encoding_name: str = "cl100k_base") -> List[str]:
    """Split text into chunks by token count."""
    encoding = tiktoken.get_encoding(encoding_name)
    tokens = encoding.encode(text)
    chunks = []
    
    for i in range(0, len(tokens), chunk_size):
        chunk_tokens = tokens[i:i + chunk_size]
        chunks.append(encoding.decode(chunk_tokens))
    
    return chunks


def generate_embeddings(chunks: List[str], model: str) -> List[List[float]]:
    """Generate embeddings for text chunks using OpenAI."""
    embeddings = []
    
    for i, chunk in enumerate(chunks):
        logger.info(f"Generating embedding {i+1}/{len(chunks)}")
        response = openai.embeddings.create(
            input=chunk,
            model=model
        )
        embeddings.append(response.data[0].embedding)
    
    return embeddings


def clear_pinecone_index(pc: Pinecone, index_name: str) -> None:
    """Delete and recreate Pinecone index."""
    logger.info(f"Checking if index '{index_name}' exists...")
    
    if index_name in pc.list_indexes().names():
        logger.warning(f"Deleting existing index '{index_name}'...")
        pc.delete_index(index_name)
        logger.info(f"Index '{index_name}' deleted successfully")
    else:
        logger.info(f"Index '{index_name}' does not exist")
    
    logger.info(f"Creating new index '{index_name}' with dimension {EMBEDDING_DIMENSION}...")
    pc.create_index(
        name=index_name,
        dimension=EMBEDDING_DIMENSION,
        metric='cosine',
        spec=ServerlessSpec(cloud='aws', region='us-east-1')
    )
    logger.info(f"Index '{index_name}' created successfully")


def process_pdf_files(pdf_dir: Path, pc: Pinecone, index_name: str) -> None:
    """Process all PDF files and upload embeddings to Pinecone."""
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    
    pdf_files = list(pdf_dir.glob("*.pdf"))
    logger.info(f"Found {len(pdf_files)} PDF files to process")
    
    if not pdf_files:
        logger.warning("No PDF files found in data/pdfs directory!")
        return
    
    index = pc.Index(index_name)
    total_chunks = 0
    
    for pdf_idx, pdf_path in enumerate(pdf_files, 1):
        logger.info(f"\n{'='*60}")
        logger.info(f"Processing file {pdf_idx}/{len(pdf_files)}: {pdf_path.name}")
        logger.info(f"{'='*60}")
        
        try:
            # Extract text from PDF
            doc = fitz.open(str(pdf_path))
            text = ""
            num_pages = len(doc)
            
            for page_num in range(num_pages):
                page = doc[page_num]
                text += page.get_text()
                logger.debug(f"  Extracted page {page_num + 1}/{num_pages}")
            
            doc.close()
            logger.info(f"Extracted {len(text)} characters from {num_pages} pages")
            
            # Chunk text
            chunks = chunk_text_by_tokens(text, chunk_size=1500)
            logger.info(f"Split into {len(chunks)} chunks")
            
            # Generate embeddings
            logger.info(f"Generating embeddings using {EMBEDDING_MODEL}...")
            embeddings = generate_embeddings(chunks, EMBEDDING_MODEL)
            logger.info(f"Generated {len(embeddings)} embeddings")
            
            # Upload to Pinecone
            logger.info(f"Uploading to Pinecone...")
            vectors_to_upsert = []
            
            for chunk_idx, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                vector_id = f"{pdf_path.stem}_chunk_{chunk_idx}"
                metadata = {
                    "id": vector_id,
                    "source": pdf_path.name,
                    "chunk": chunk_idx,
                    "text": chunk
                }
                vectors_to_upsert.append((vector_id, embedding, metadata))
            
            # Batch upsert
            index.upsert(vectors=vectors_to_upsert)
            total_chunks += len(chunks)
            logger.info(f"Uploaded {len(chunks)} vectors for {pdf_path.name}")
            
        except Exception as e:
            logger.error(f"Error processing {pdf_path.name}: {str(e)}")
            continue
    
    logger.info(f"\n{'='*60}")
    logger.info(f"COMPLETE! Processed {len(pdf_files)} files, {total_chunks} total chunks")
    logger.info(f"{'='*60}")


def main():
    """Main execution function."""
    logger.info("="*60)
    logger.info("STARTING DATABASE CLEAR AND RE-EMBEDDING PROCESS")
    logger.info("="*60)
    
    # Load environment variables
    load_dotenv()
    
    # Get API keys
    pinecone_api_key = os.getenv("PINECONE_API_KEY")
    openai_api_key = os.getenv("OPENAI_API_KEY")
    
    if not pinecone_api_key or not openai_api_key:
        logger.error("ERROR: API keys not found in .env file")
        return
    
    logger.info("API keys loaded")
    logger.info(f"Configuration:")
    logger.info(f"   - Index Name: {PINECONE_INDEX_NAME}")
    logger.info(f"   - Embedding Model: {EMBEDDING_MODEL}")
    logger.info(f"   - Embedding Dimension: {EMBEDDING_DIMENSION}")
    
    # Set OpenAI API key
    openai.api_key = openai_api_key
    
    # Initialize Pinecone
    logger.info("Connecting to Pinecone...")
    pc = Pinecone(api_key=pinecone_api_key)
    logger.info("Connected to Pinecone")
    
    # Clear and recreate index
    clear_pinecone_index(pc, PINECONE_INDEX_NAME)
    
    # Wait for index to be ready
    import time
    logger.info("Waiting for index to be ready...")
    time.sleep(10)
    logger.info("Index should be ready")
    
    # Process PDF files from both directories
    pdf_dir_pdfs = Path(__file__).parent.parent / "data" / "pdfs"
    pdf_dir_proposals = Path(__file__).parent.parent / "data" / "proposals"
    
    # Process pdfs directory
    if pdf_dir_pdfs.exists():
        logger.info(f"\nProcessing PDFs from: {pdf_dir_pdfs}")
        process_pdf_files(pdf_dir_pdfs, pc, PINECONE_INDEX_NAME)
    else:
        logger.warning(f"PDF directory not found: {pdf_dir_pdfs}")
    
    # Process proposals directory
    if pdf_dir_proposals.exists():
        logger.info(f"\nProcessing PDFs from: {pdf_dir_proposals}")
        process_pdf_files(pdf_dir_proposals, pc, PINECONE_INDEX_NAME)
    else:
        logger.warning(f"Proposals directory not found: {pdf_dir_proposals}")
    
    logger.info("\n" + "="*60)
    logger.info("ALL OPERATIONS COMPLETED SUCCESSFULLY!")
    logger.info("="*60)
    logger.info("Check 'reembedding.log' for detailed logs")


if __name__ == "__main__":
    main()
