"""Base classes for molecular embedding providers."""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from rich.console import Console

console = Console()


@dataclass
class MolecularEmbeddingConfig:
    """Configuration for molecular embedding providers."""
    
    provider: str
    model_name: str
    batch_size: int = 32
    device: str = "cpu"
    max_length: int = 512


class MolecularEmbeddingProvider(ABC):
    """
    Abstract base class for molecular embedding providers.
    
    Molecular embeddings convert SMILES strings into dense vector representations
    using pre-trained chemical language models like ChemBERTa or MolBERT.
    """
    
    def __init__(self, config: MolecularEmbeddingConfig):
        """
        Initialize the embedding provider.
        
        Args:
            config: Configuration for the provider
        """
        self.config = config
        self.provider_name = config.provider
        self.model_name = config.model_name
        self.batch_size = config.batch_size
        self.device = config.device
    
    @abstractmethod
    def embed_smiles(self, smiles: str) -> List[float]:
        """
        Generate an embedding for a single SMILES string.
        
        Args:
            smiles: SMILES string representation of a molecule
            
        Returns:
            Embedding vector as a list of floats
        """
        pass
    
    @abstractmethod
    def embed_batch(self, smiles_list: List[str]) -> List[List[float]]:
        """
        Generate embeddings for a batch of SMILES strings.
        
        Args:
            smiles_list: List of SMILES strings
            
        Returns:
            List of embedding vectors
        """
        pass
    
    def get_embedding_dimension(self) -> int:
        """
        Get the dimension of the embedding vectors.
        
        Returns:
            Dimension of embeddings produced by this provider
        """
        # Default implementation - subclasses should override
        return 768
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(model='{self.model_name}')>"


class MockMolecularEmbeddingProvider(MolecularEmbeddingProvider):
    """
    Mock embedding provider for testing.
    
    Generates random embeddings without requiring actual ML models.
    """
    
    def __init__(self, config: MolecularEmbeddingConfig):
        """Initialize mock provider."""
        super().__init__(config)
        self.embedding_dim = 768  # Standard dimension
        console.print("[yellow]Using mock molecular embeddings (for testing only)[/yellow]")
    
    def embed_smiles(self, smiles: str) -> List[float]:
        """Generate a mock embedding."""
        import random
        random.seed(hash(smiles) % (2**32))  # Deterministic for same SMILES
        return [random.random() for _ in range(self.embedding_dim)]
    
    def embed_batch(self, smiles_list: List[str]) -> List[List[float]]:
        """Generate mock embeddings for a batch."""
        return [self.embed_smiles(smiles) for smiles in smiles_list]
    
    def get_embedding_dimension(self) -> int:
        """Get embedding dimension."""
        return self.embedding_dim


def create_molecular_embedder(
    provider_name: str,
    config: Dict[str, Any],
    credentials: Optional[Dict[str, Any]] = None
) -> MolecularEmbeddingProvider:
    """
    Factory function to create a molecular embedding provider.
    
    Args:
        provider_name: Name of the provider (chemberta, molbert, mock)
        config: Configuration dictionary
        credentials: Optional credentials dictionary (not needed for most providers)
        
    Returns:
        MolecularEmbeddingProvider instance
        
    Raises:
        ValueError: If provider is not recognized
    """
    # Create config object
    embedding_config = MolecularEmbeddingConfig(
        provider=provider_name,
        model_name=config.get("model_name", "seyonec/ChemBERTa-zinc-base-v1"),
        batch_size=config.get("batch_size", 32),
        device=config.get("device", "cpu"),
        max_length=config.get("max_length", 512),
    )
    
    # Import provider classes conditionally
    if provider_name == "mock":
        return MockMolecularEmbeddingProvider(embedding_config)
    
    elif provider_name == "chemberta":
        try:
            from ndc_embeddings.pipelines.molecular_embedding.providers.chemberta import ChemBERTaEmbedder
            return ChemBERTaEmbedder(embedding_config)
        except ImportError as e:
            console.print(f"[red]Error importing ChemBERTa provider: {e}[/red]")
            console.print("[yellow]Install torch dependencies: pip install ndc-embeddings[torch][/yellow]")
            raise
    
    elif provider_name == "molbert":
        try:
            from ndc_embeddings.pipelines.molecular_embedding.providers.molbert import MolBERTEmbedder
            return MolBERTEmbedder(embedding_config)
        except ImportError as e:
            console.print(f"[red]Error importing MolBERT provider: {e}[/red]")
            console.print("[yellow]Install torch dependencies: pip install ndc-embeddings[torch][/yellow]")
            raise
    
    else:
        raise ValueError(
            f"Unknown molecular embedding provider: {provider_name}. "
            f"Available providers: mock, chemberta, molbert"
        )

