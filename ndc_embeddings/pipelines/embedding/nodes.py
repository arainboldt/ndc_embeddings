"""Nodes for embedding generation pipeline."""

import json
from pathlib import Path
from typing import Dict, List, Any

import pandas as pd
from rich.console import Console
from rich.progress import track

from ndc_embeddings.database.operations import DatabaseManager, get_all_drugs
from ndc_embeddings.database.schema import Drug
from ndc_embeddings.pipelines.embedding.base import EmbeddingConfig, create_embedder

console = Console()


def load_drugs_from_database(db_manager: DatabaseManager, limit: int = None) -> pd.DataFrame:
    """
    Load all drugs from the database for embedding.
    
    Args:
        db_manager: Database manager instance
        limit: Optional limit on number of drugs to load
        
    Returns:
        DataFrame with drug information
    """
    console.print(f"[blue]Loading drugs from database...[/blue]")
    
    with db_manager.get_session() as session:
        drugs = get_all_drugs(session, limit=limit)
        
        # Convert to DataFrame
        drug_records = []
        for drug in drugs:
            drug_records.append({
                'drug_id': drug.id,
                'ndc_code': drug.ndc_code,
                'brand_name': drug.brand_name,
                'generic_name': drug.generic_name,
                'product_type': drug.product_type,
                'route': drug.route,
                'dosage_form': drug.dosage_form,
                'labeler_name': drug.labeler_name,
                'marketing_category': drug.marketing_category,
            })
        
        df = pd.DataFrame(drug_records)
        
    console.print(f"[green]Loaded {len(df)} drugs from database[/green]")
    return df


def create_drug_text_for_embedding(drugs_df: pd.DataFrame) -> pd.DataFrame:
    """
    Create text representations of drugs for embedding.
    
    This function combines all available drug information into a
    comprehensive text representation that captures the drug's identity,
    purpose, and characteristics.
    
    Args:
        drugs_df: DataFrame with drug information
        
    Returns:
        DataFrame with added 'embedding_text' column
    """
    console.print(f"[blue]Creating text representations for {len(drugs_df)} drugs...[/blue]")
    
    def create_text(row: pd.Series) -> str:
        """Create text representation for a single drug."""
        parts = []
        
        # Brand and generic names
        if pd.notna(row.get('brand_name')):
            parts.append(f"Brand Name: {row['brand_name']}")
        if pd.notna(row.get('generic_name')):
            parts.append(f"Generic Name: {row['generic_name']}")
        
        # Product information
        if pd.notna(row.get('product_type')):
            parts.append(f"Product Type: {row['product_type']}")
        if pd.notna(row.get('dosage_form')):
            parts.append(f"Dosage Form: {row['dosage_form']}")
        if pd.notna(row.get('route')):
            parts.append(f"Route: {row['route']}")
        
        # Manufacturer
        if pd.notna(row.get('labeler_name')):
            parts.append(f"Manufacturer: {row['labeler_name']}")
        
        # Marketing category
        if pd.notna(row.get('marketing_category')):
            parts.append(f"Marketing Category: {row['marketing_category']}")
        
        # NDC code
        parts.append(f"NDC Code: {row['ndc_code']}")
        
        return " | ".join(parts)
    
    # Create text for each drug
    drugs_df['embedding_text'] = drugs_df.apply(create_text, axis=1)
    
    console.print(f"[green]Created text representations[/green]")
    return drugs_df


def generate_embeddings(
    drugs_df: pd.DataFrame,
    embedding_config: Dict[str, Any]
) -> pd.DataFrame:
    """
    Generate embeddings for drug texts.
    
    Args:
        drugs_df: DataFrame with 'embedding_text' column
        embedding_config: Configuration for embedding provider
        
    Returns:
        DataFrame with added 'embedding' column
    """
    console.print(f"[blue]Generating embeddings for {len(drugs_df)} drugs...[/blue]")
    
    # Create embedding configuration
    config = EmbeddingConfig(**embedding_config)
    
    # Create embedder
    embedder = create_embedder(config)
    
    # Get texts
    texts = drugs_df['embedding_text'].tolist()
    
    # Generate embeddings in batches
    batch_size = config.batch_size
    all_embeddings = []
    
    for i in track(range(0, len(texts), batch_size), description="Generating embeddings"):
        batch_texts = texts[i:i + batch_size]
        batch_embeddings = embedder.embed_batch(batch_texts)
        all_embeddings.extend(batch_embeddings)
    
    # Add embeddings to DataFrame
    drugs_df['embedding'] = all_embeddings
    
    console.print(f"[green]Generated {len(all_embeddings)} embeddings[/green]")
    return drugs_df


def save_embeddings_to_jsonl(drugs_df: pd.DataFrame, output_path: str) -> str:
    """
    Save embeddings to JSONL file.
    
    Each line in the JSONL file contains:
    - drug_id
    - ndc_code
    - embedding_vector
    - metadata (brand_name, generic_name, etc.)
    
    Args:
        drugs_df: DataFrame with embeddings
        output_path: Path to output JSONL file
        
    Returns:
        Path to the output file
    """
    console.print(f"[blue]Saving embeddings to {output_path}...[/blue]")
    
    # Create parent directory if needed
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    
    # Write JSONL file
    with open(output_path, 'w') as f:
        for _, row in drugs_df.iterrows():
            record = {
                'drug_id': int(row['drug_id']),
                'ndc_code': row['ndc_code'],
                'embedding': row['embedding'],
                'metadata': {
                    'brand_name': row.get('brand_name'),
                    'generic_name': row.get('generic_name'),
                    'product_type': row.get('product_type'),
                    'dosage_form': row.get('dosage_form'),
                    'route': row.get('route'),
                    'labeler_name': row.get('labeler_name'),
                    'marketing_category': row.get('marketing_category'),
                }
            }
            
            # Write as JSON line
            f.write(json.dumps(record) + '\n')
    
    console.print(f"[green]Saved {len(drugs_df)} embeddings to {output_path}[/green]")
    return output_path


def log_embedding_stats(drugs_df: pd.DataFrame) -> None:
    """
    Log statistics about generated embeddings.
    
    Args:
        drugs_df: DataFrame with embeddings
    """
    if 'embedding' not in drugs_df.columns:
        console.print("[yellow]No embeddings found in DataFrame[/yellow]")
        return
    
    # Get embedding dimension
    first_embedding = drugs_df['embedding'].iloc[0]
    embedding_dim = len(first_embedding) if first_embedding else 0
    
    console.print("\n[bold cyan]Embedding Statistics:[/bold cyan]")
    console.print(f"  Total drugs embedded: {len(drugs_df)}")
    console.print(f"  Embedding dimension: {embedding_dim}")
    console.print(f"  Average text length: {drugs_df['embedding_text'].str.len().mean():.0f} characters")
    console.print()

