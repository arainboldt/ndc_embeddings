"""MolBERT molecular embedding provider."""

from typing import List
import warnings

from rich.console import Console

# Import guards for optional dependencies
try:
    import torch
    from transformers import AutoModel, AutoTokenizer
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    torch = None
    AutoModel = None
    AutoTokenizer = None

from ndc_embeddings.pipelines.molecular_embedding.base import (
    MolecularEmbeddingProvider,
    MolecularEmbeddingConfig,
)

console = Console()


class MolBERTEmbedder(MolecularEmbeddingProvider):
    """
    MolBERT molecular embedding provider.
    
    Uses pre-trained MolBERT models to generate embeddings from SMILES strings.
    MolBERT is trained on molecular structures and chemical properties.
    
    Note: MolBERT models may be available through different sources:
    - Some are available on Hugging Face (e.g., "seyonec/MolBERT")
    - Original implementation may require custom loading
    
    This implementation uses Hugging Face AutoModel for compatibility.
    """
    
    def __init__(self, config: MolecularEmbeddingConfig):
        """
        Initialize MolBERT embedder.
        
        Args:
            config: Configuration for the embedder
            
        Raises:
            ImportError: If torch or transformers are not installed
        """
        if not TORCH_AVAILABLE:
            raise ImportError(
                "MolBERT requires torch and transformers. "
                "Install with: pip install ndc-embeddings[torch]"
            )
        
        super().__init__(config)
        
        # If model name contains "molbert" (case insensitive), it's MolBERT
        # Otherwise, default to a known MolBERT-compatible model
        if "molbert" not in self.model_name.lower():
            console.print(
                f"[yellow]Model '{self.model_name}' may not be a MolBERT model. "
                f"Consider using 'seyonec/MolBERT' or similar.[/yellow]"
            )
        
        console.print(f"[blue]Loading MolBERT model: {self.model_name}[/blue]")
        
        # Load tokenizer and model
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.model = AutoModel.from_pretrained(self.model_name)
            
            # Move model to device
            self.model.to(self.device)
            self.model.eval()  # Set to evaluation mode
            
            console.print(f"[green]MolBERT model loaded on {self.device}[/green]")
            
        except Exception as e:
            console.print(f"[red]Error loading MolBERT model: {e}[/red]")
            console.print(
                "[yellow]MolBERT models may not be widely available on Hugging Face. "
                "Consider using ChemBERTa instead, or provide a custom model path.[/yellow]"
            )
            raise
        
        # Suppress warnings
        warnings.filterwarnings("ignore", category=UserWarning)
    
    def embed_smiles(self, smiles: str) -> List[float]:
        """
        Generate an embedding for a single SMILES string.
        
        Args:
            smiles: SMILES string representation of a molecule
            
        Returns:
            Embedding vector (typically 768-dimensional for BERT-based models)
        """
        # Tokenize the SMILES
        inputs = self.tokenizer(
            smiles,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=self.config.max_length,
        )
        
        # Move inputs to device
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        # Generate embeddings
        with torch.no_grad():
            outputs = self.model(**inputs)
        
        # Extract the [CLS] token embedding (first token)
        # This is the standard approach for BERT-based models
        cls_embedding = outputs.last_hidden_state[:, 0, :]
        
        # Convert to list
        embedding = cls_embedding.cpu().numpy()[0].tolist()
        
        return embedding
    
    def embed_batch(self, smiles_list: List[str]) -> List[List[float]]:
        """
        Generate embeddings for a batch of SMILES strings.
        
        Args:
            smiles_list: List of SMILES strings
            
        Returns:
            List of embedding vectors
        """
        if not smiles_list:
            return []
        
        # Tokenize the entire batch
        inputs = self.tokenizer(
            smiles_list,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=self.config.max_length,
        )
        
        # Move inputs to device
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        # Generate embeddings
        with torch.no_grad():
            outputs = self.model(**inputs)
        
        # Extract the [CLS] token embeddings
        cls_embeddings = outputs.last_hidden_state[:, 0, :]
        
        # Convert to list of lists
        embeddings = cls_embeddings.cpu().numpy().tolist()
        
        return embeddings
    
    def get_embedding_dimension(self) -> int:
        """
        Get the dimension of the embedding vectors.
        
        Returns:
            Hidden size of the model (typically 768 for base models)
        """
        return self.model.config.hidden_size

