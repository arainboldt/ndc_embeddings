"""ChemBERTa molecular embedding provider."""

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


class ChemBERTaEmbedder(MolecularEmbeddingProvider):
    """
    ChemBERTa molecular embedding provider.
    
    Uses pre-trained ChemBERTa models from Hugging Face to generate
    embeddings from SMILES strings.
    
    Default model: seyonec/ChemBERTa-zinc-base-v1
    - Trained on 77M SMILES from ZINC15
    - 768-dimensional embeddings
    - Based on RoBERTa architecture
    """
    
    def __init__(self, config: MolecularEmbeddingConfig):
        """
        Initialize ChemBERTa embedder.
        
        Args:
            config: Configuration for the embedder
            
        Raises:
            ImportError: If torch or transformers are not installed
        """
        if not TORCH_AVAILABLE:
            raise ImportError(
                "ChemBERTa requires torch and transformers. "
                "Install with: pip install ndc-embeddings[torch]"
            )
        
        super().__init__(config)
        
        console.print(f"[blue]Loading ChemBERTa model: {self.model_name}[/blue]")
        
        # Load tokenizer and model
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.model = AutoModel.from_pretrained(self.model_name)
            
            # Move model to device
            self.model.to(self.device)
            self.model.eval()  # Set to evaluation mode
            
            console.print(f"[green]ChemBERTa model loaded on {self.device}[/green]")
            
        except Exception as e:
            console.print(f"[red]Error loading ChemBERTa model: {e}[/red]")
            raise
        
        # Suppress warnings
        warnings.filterwarnings("ignore", category=UserWarning)
    
    def embed_smiles(self, smiles: str) -> List[float]:
        """
        Generate an embedding for a single SMILES string.
        
        Args:
            smiles: SMILES string representation of a molecule
            
        Returns:
            768-dimensional embedding vector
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
        # Shape: [batch_size, hidden_size]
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
            List of 768-dimensional embedding vectors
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
        # Shape: [batch_size, hidden_size]
        cls_embeddings = outputs.last_hidden_state[:, 0, :]
        
        # Convert to list of lists
        embeddings = cls_embeddings.cpu().numpy().tolist()
        
        return embeddings
    
    def get_embedding_dimension(self) -> int:
        """
        Get the dimension of the embedding vectors.
        
        Returns:
            768 for ChemBERTa base models
        """
        return self.model.config.hidden_size

