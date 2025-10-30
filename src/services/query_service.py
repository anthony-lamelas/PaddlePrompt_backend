"""Service for handling document queries."""

import os
from typing import List, Dict
from dotenv import load_dotenv
from pinecone import Pinecone
from langchain_pinecone import PineconeVectorStore
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate
from pydantic import SecretStr

from ..config.globals import (
    SYSTEM_PROMPT,
    SYSTEM_PROMPT_WITH_HISTORY,
    RETRIEVER_K,
    RETRIEVER_SCORE_THRESHOLD,
    LLM_TEMPERATURE,
    LLM_TEMPERATURE_WITH_HISTORY,
    LLM_MODEL,
    FREQUENCY_PENALTY,
    PRESENCE_PENALTY,
    PINECONE_INDEX_NAME,
    EMBEDDING_MODEL,
    DEFAULT_FALLBACK_MESSAGE,
)


class QueryService:
    """Service for querying documents using RAG."""

    def __init__(self):
        """Initialize the query service with API keys and models."""
        load_dotenv()
        
        self.pinecone_api_key = os.getenv("PINECONE_API_KEY")
        self.openai_api_key = os.getenv("OPENAI_API_KEY")

        if not self.pinecone_api_key or not self.openai_api_key:
            raise ValueError("API keys not set in .env file")

        self._embedding_model = None
        self._pinecone_index = None
        self._vector_store = None

    @property
    def embedding_model(self):
        """Lazy load embedding model."""
        if self._embedding_model is None:
            self._embedding_model = OpenAIEmbeddings(
                api_key=SecretStr(self.openai_api_key),
                model=EMBEDDING_MODEL  # Use text-embedding-3-large
            )
        return self._embedding_model

    @property
    def pinecone_index(self):
        """Lazy load Pinecone index."""
        if self._pinecone_index is None:
            pc = Pinecone(api_key=self.pinecone_api_key)
            self._pinecone_index = pc.Index(PINECONE_INDEX_NAME)
        return self._pinecone_index

    @property
    def vector_store(self):
        """Lazy load vector store."""
        if self._vector_store is None:
            self._vector_store = PineconeVectorStore(
                index=self.pinecone_index,
                embedding=self.embedding_model,
                text_key="text"
            )
        return self._vector_store

    def _create_llm(self, with_history: bool = False) -> ChatOpenAI:
        """Create and configure the LLM."""
        if with_history:
            return ChatOpenAI(
                temperature=LLM_TEMPERATURE_WITH_HISTORY,
                api_key=SecretStr(self.openai_api_key),
                model=LLM_MODEL,
                frequency_penalty=FREQUENCY_PENALTY,
                presence_penalty=PRESENCE_PENALTY
            )
        else:
            return ChatOpenAI(
                temperature=LLM_TEMPERATURE,
                api_key=SecretStr(self.openai_api_key),
                model=LLM_MODEL
            )

    def _create_retriever(self):
        """Create the document retriever."""
        return self.vector_store.as_retriever(
            search_kwargs={
                "k": RETRIEVER_K,
                "score_threshold": RETRIEVER_SCORE_THRESHOLD
            }
        )

    def _setup_qa_chain(self, with_history: bool = False):
        """Set up the QA chain."""
        llm = self._create_llm(with_history=with_history)
        retriever = self._create_retriever()

        system_prompt = SYSTEM_PROMPT_WITH_HISTORY if with_history else SYSTEM_PROMPT
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", "{input}"),
        ])

        question_answer_chain = create_stuff_documents_chain(llm, prompt)
        rag_chain = create_retrieval_chain(retriever, question_answer_chain)
        
        return rag_chain

    def _format_conversation_history(self, conversation_history: List[Dict[str, str]]) -> str:
        """Format conversation history for the prompt."""
        if not conversation_history:
            return ""
        
        return "\n".join([
            f"{'User' if msg['role'] == 'user' else 'Assistant'}: {msg['content']}"
            for msg in conversation_history
        ])

    def _validate_answer(self, answer: str) -> str:
        """Validate and potentially enhance the answer."""
        if len(answer) == 0 or len(answer.strip()) < 10:
            return DEFAULT_FALLBACK_MESSAGE
        return answer

    def query_documents(self, question: str) -> str:
        """Query the vector database with a question.
        
        Args:
            question: The question to query
            
        Returns:
            The answer from the LLM
        """
        qa_chain = self._setup_qa_chain(with_history=False)
        response = qa_chain.invoke({"input": question})
        return self._validate_answer(response['answer'])

    def query_documents_with_history(
        self, 
        question: str, 
        conversation_history: List[Dict[str, str]]
    ) -> str:
        """Query the vector database with a question and conversation history.
        
        Args:
            question: The question to query
            conversation_history: List of previous conversation messages
            
        Returns:
            The answer from the LLM
        """
        qa_chain = self._setup_qa_chain(with_history=True)
        
        formatted_history = self._format_conversation_history(conversation_history)
        
        response = qa_chain.invoke({
            "input": question,
            "conversation_history": formatted_history
        })

        return self._validate_answer(response['answer'])
