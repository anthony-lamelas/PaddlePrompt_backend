"""Script for querying the vector database."""

import os
from dotenv import load_dotenv
from pinecone import Pinecone
from langchain_pinecone import PineconeVectorStore
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate
from pydantic import SecretStr

from .config.globals import (
    SYSTEM_PROMPT,
    SYSTEM_PROMPT_WITH_HISTORY,
    LLM_MODEL,
    LLM_TEMPERATURE,
    LLM_TEMPERATURE_WITH_HISTORY,
    FREQUENCY_PENALTY,
    PRESENCE_PENALTY,
    RETRIEVER_K,
    RETRIEVER_SCORE_THRESHOLD,
    PINECONE_INDEX_NAME,
    EMBEDDING_MODEL,
    DEFAULT_FALLBACK_MESSAGE,
)

def setup_qa_chain():
    """Set up the QA chain with Pinecone and OpenAI."""
    load_dotenv()

    # Get API keys
    pinecone_api_key = os.getenv("PINECONE_API_KEY")
    openai_api_key = os.getenv("OPENAI_API_KEY")

    if not pinecone_api_key or not openai_api_key:
        raise ValueError("API keys not set in .env file")

    # Initialize Pinecone
    pc = Pinecone(api_key=pinecone_api_key)
    index = pc.Index(PINECONE_INDEX_NAME)

    # Set up OpenAI components
    embedding_model = OpenAIEmbeddings(
        api_key=SecretStr(openai_api_key),
        model=EMBEDDING_MODEL  
    )
    llm = ChatOpenAI(
        temperature=LLM_TEMPERATURE, 
        api_key=SecretStr(openai_api_key),
        model=LLM_MODEL
    )

    # Create vector store and retriever
    vector_store = PineconeVectorStore(
        index=index,
        embedding=embedding_model,
        text_key="text"
    )
    retriever = vector_store.as_retriever(
        search_kwargs={"k": RETRIEVER_K, "score_threshold": RETRIEVER_SCORE_THRESHOLD}
    )

    # Create system prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", "{input}"),
    ])

    # Create document chain and retrieval chain
    question_answer_chain = create_stuff_documents_chain(llm, prompt)
    rag_chain = create_retrieval_chain(retriever, question_answer_chain)
    
    return rag_chain

def setup_qa_chain_with_history():
    """Set up the QA chain with conversation history support."""
    load_dotenv()

    # Get API keys
    pinecone_api_key = os.getenv("PINECONE_API_KEY")
    openai_api_key = os.getenv("OPENAI_API_KEY")

    if not pinecone_api_key or not openai_api_key:
        raise ValueError("API keys not set in .env file")

    # Initialize Pinecone
    pc = Pinecone(api_key=pinecone_api_key)
    index = pc.Index(PINECONE_INDEX_NAME)

    # Set up OpenAI components
    embedding_model = OpenAIEmbeddings(
        api_key=SecretStr(openai_api_key),
        model=EMBEDDING_MODEL  # Use text-embedding-3-large
    )
    llm = ChatOpenAI(
        temperature=LLM_TEMPERATURE_WITH_HISTORY, 
        api_key=SecretStr(openai_api_key),
        model=LLM_MODEL,
        frequency_penalty=FREQUENCY_PENALTY,
        presence_penalty=PRESENCE_PENALTY
    )

    # Create vector store and retriever
    vector_store = PineconeVectorStore(
        index=index,
        embedding=embedding_model,
        text_key="text"
    )
    retriever = vector_store.as_retriever(
        search_kwargs={"k": RETRIEVER_K, "score_threshold": RETRIEVER_SCORE_THRESHOLD}
    )

    # Create system prompt with conversation history support
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT_WITH_HISTORY),
        ("human", "{input}"),
    ])

    # Create document chain and retrieval chain
    question_answer_chain = create_stuff_documents_chain(llm, prompt)
    rag_chain = create_retrieval_chain(retriever, question_answer_chain)
    
    return rag_chain

def query_documents(question: str) -> str:
    """Query the vector database with a question."""
    qa_chain = setup_qa_chain()
    response = qa_chain.invoke({"input": question})

    # If the answer is empty or very short, try to provide a more helpful response
    if len(response['answer']) == 0 or len(response['answer'].strip()) < 10:
        return DEFAULT_FALLBACK_MESSAGE
    return response['answer']

def query_documents_with_history(question: str, conversation_history: list) -> str:
    """Query the vector database with a question and conversation history."""
    qa_chain = setup_qa_chain_with_history()
    
    # Format conversation history for the prompt
    formatted_history = ""
    if conversation_history:
        formatted_history = "\n".join([
            f"{'User' if msg['role'] == 'user' else 'Assistant'}: {msg['content']}" 
            for msg in conversation_history
        ])
    
    response = qa_chain.invoke({
        "input": question,
        "conversation_history": formatted_history
    })

    # If the answer is empty or very short, try to provide a more helpful response
    if len(response['answer']) == 0 or len(response['answer'].strip()) < 10:
        return DEFAULT_FALLBACK_MESSAGE
    return response['answer']

if __name__ == "__main__":
    question = "How do I make a canoe?"
    answer = query_documents(question)
    print("\nQuestion:", question)
    print("\nAnswer:", answer) 