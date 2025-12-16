"""Base classes for embedding generation."""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class EmbeddingConfig(BaseModel):
    """Configuration for embedding generation."""
    
    provider: str = Field(..., description="Embedding provider (gemini, grok, openai, etc.)")
    model: str = Field(..., description="Model name/identifier")
    api_key: Optional[str] = Field(default=None, description="API key for the provider")
    endpoint: Optional[str] = Field(default=None, description="API endpoint URL")
    batch_size: int = Field(default=100, description="Batch size for embedding generation")
    max_retries: int = Field(default=3, description="Maximum number of retries on failure")
    timeout: int = Field(default=30, description="Request timeout in seconds")
    
    class Config:
        extra = "allow"  # Allow provider-specific config


class EmbeddingProvider(ABC):
    """
    Abstract base class for embedding providers.
    
    This interface allows plugging in different embedding APIs
    (Gemini, Grok, OpenAI, etc.) without changing the pipeline code.
    """
    
    def __init__(self, config: EmbeddingConfig):
        """
        Initialize the embedding provider.
        
        Args:
            config: Embedding configuration
        """
        self.config = config
        self.provider = config.provider
        self.model = config.model
        self._validate_config()
    
    def _validate_config(self) -> None:
        """
        Validate the embedding configuration.
        
        Raises:
            ValueError: If configuration is invalid
        """
        if not self.config.model:
            raise ValueError("model is required")
    
    @abstractmethod
    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding for a single text.
        
        Args:
            text: Input text to embed
            
        Returns:
            Embedding vector as list of floats
            
        Raises:
            Exception: If embedding generation fails
        """
        pass
    
    @abstractmethod
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for a batch of texts.
        
        Args:
            texts: List of input texts to embed
            
        Returns:
            List of embedding vectors
            
        Raises:
            Exception: If embedding generation fails
        """
        pass
    
    def get_embedding_dimension(self) -> Optional[int]:
        """
        Get the dimension of embeddings produced by this provider.
        
        Returns:
            Embedding dimension or None if unknown
        """
        return None
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(provider='{self.provider}', model='{self.model}')>"


class GeminiEmbedder(EmbeddingProvider):
    """Embedding provider for Google Gemini API."""
    
    def _validate_config(self) -> None:
        super()._validate_config()
        if not self.config.api_key:
            raise ValueError("api_key is required for Gemini")
    
    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding using Gemini API.
        
        Args:
            text: Input text
            
        Returns:
            Embedding vector
        """
        # TODO: Implement Gemini API call
        # This is a placeholder for the actual implementation
        raise NotImplementedError(
            "Gemini embedding implementation pending. "
            "Install google-generativeai and implement API call."
        )
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for batch using Gemini API.
        
        Args:
            texts: List of input texts
            
        Returns:
            List of embedding vectors
        """
        # TODO: Implement batch embedding
        # For now, fall back to sequential processing
        return [self.embed_text(text) for text in texts]


class GrokEmbedder(EmbeddingProvider):
    """Embedding provider for Grok API."""
    
    def _validate_config(self) -> None:
        super()._validate_config()
        if not self.config.api_key:
            raise ValueError("api_key is required for Grok")
    
    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding using Grok API.
        
        Args:
            text: Input text
            
        Returns:
            Embedding vector
        """
        # TODO: Implement Grok API call
        raise NotImplementedError(
            "Grok embedding implementation pending. "
            "Implement API call based on Grok's embedding API."
        )
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for batch using Grok API.
        
        Args:
            texts: List of input texts
            
        Returns:
            List of embedding vectors
        """
        # TODO: Implement batch embedding
        return [self.embed_text(text) for text in texts]


class OpenAIEmbedder(EmbeddingProvider):
    """Embedding provider for OpenAI API."""
    
    def _validate_config(self) -> None:
        super()._validate_config()
        if not self.config.api_key:
            raise ValueError("api_key is required for OpenAI")
    
    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding using OpenAI API.
        
        Args:
            text: Input text
            
        Returns:
            Embedding vector
        """
        # TODO: Implement OpenAI API call
        raise NotImplementedError(
            "OpenAI embedding implementation pending. "
            "Install openai package and implement API call."
        )
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for batch using OpenAI API.
        
        Args:
            texts: List of input texts
            
        Returns:
            List of embedding vectors
        """
        # TODO: Implement batch embedding
        return [self.embed_text(text) for text in texts]


class MockEmbedder(EmbeddingProvider):
    """Mock embedding provider for testing."""
    
    def __init__(self, config: EmbeddingConfig, dimension: int = 384):
        """
        Initialize mock embedder.
        
        Args:
            config: Embedding configuration
            dimension: Dimension of mock embeddings
        """
        super().__init__(config)
        self.dimension = dimension
    
    def embed_text(self, text: str) -> List[float]:
        """
        Generate mock embedding (hash-based for consistency).
        
        Args:
            text: Input text
            
        Returns:
            Mock embedding vector
        """
        import hashlib
        import numpy as np
        
        # Create deterministic embedding based on text hash
        text_hash = int(hashlib.md5(text.encode()).hexdigest(), 16)
        np.random.seed(text_hash % (2**32))
        
        return np.random.randn(self.dimension).tolist()
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate mock embeddings for batch.
        
        Args:
            texts: List of input texts
            
        Returns:
            List of mock embedding vectors
        """
        return [self.embed_text(text) for text in texts]
    
    def get_embedding_dimension(self) -> int:
        """Get dimension of mock embeddings."""
        return self.dimension


def create_embedder(config: EmbeddingConfig) -> EmbeddingProvider:
    """
    Factory function to create an embedding provider.
    
    Args:
        config: Embedding configuration
        
    Returns:
        EmbeddingProvider instance
        
    Raises:
        ValueError: If provider is not supported
    """
    provider_map = {
        "gemini": GeminiEmbedder,
        "grok": GrokEmbedder,
        "openai": OpenAIEmbedder,
        "mock": MockEmbedder,
    }
    
    provider_class = provider_map.get(config.provider.lower())
    
    if provider_class is None:
        raise ValueError(
            f"Unsupported embedding provider: {config.provider}. "
            f"Supported providers: {list(provider_map.keys())}"
        )
    
    return provider_class(config)

