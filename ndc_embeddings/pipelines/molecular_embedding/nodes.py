"""Pipeline nodes for molecular embedding generation."""

import json
from typing import Dict, Any, Optional
from pathlib import Path

import pandas as pd
from rich.console import Console
from rich.progress import track

from ndc_embeddings.pipelines.molecular_embedding.base import create_molecular_embedder
from ndc_embeddings.database.operations import DatabaseManager

console = Console()


def load_compounds_with_smiles(db_manager: DatabaseManager) -> pd.DataFrame:
    """
    Load active compounds with SMILES strings from the database.
    
    Args:
        db_manager: DatabaseManager instance
        
    Returns:
        DataFrame with columns: compound_id, drug_id, name, smiles
    """
    from ndc_embeddings.database.schema import ActiveCompound, Drug
    
    console.print("[blue]Loading compounds with SMILES from database...[/blue]")
    
    with db_manager.get_session() as session:
        # Query all active compounds that have SMILES
        compounds = (
            session.query(
                ActiveCompound.id,
                ActiveCompound.drug_id,
                ActiveCompound.name,
                ActiveCompound.smiles,
                ActiveCompound.pubchem_cid,
                Drug.ndc_code,
                Drug.brand_name,
                Drug.generic_name,
            )
            .join(Drug, ActiveCompound.drug_id == Drug.id)
            .filter(ActiveCompound.smiles.isnot(None))
            .all()
        )
        
        # Convert to list of dicts
        compounds_data = [
            {
                "compound_id": c.id,
                "drug_id": c.drug_id,
                "name": c.name,
                "smiles": c.smiles,
                "pubchem_cid": c.pubchem_cid,
                "ndc_code": c.ndc_code,
                "brand_name": c.brand_name,
                "generic_name": c.generic_name,
            }
            for c in compounds
        ]
    
    df = pd.DataFrame(compounds_data)
    
    console.print(f"[green]Loaded {len(df)} compounds with SMILES[/green]")
    
    if df.empty:
        console.print("[yellow]No compounds with SMILES found. Run pubchem_ingestion pipeline first.[/yellow]")
    
    return df


def generate_molecular_embeddings(
    compounds_df: pd.DataFrame,
    config: Dict[str, Any],
    credentials: Optional[Dict[str, Any]] = None
) -> pd.DataFrame:
    """
    Generate molecular embeddings for compounds using SMILES strings.
    
    Args:
        compounds_df: DataFrame with compound data including SMILES
        config: Configuration dictionary
        credentials: Optional credentials (not typically needed for molecular embeddings)
        
    Returns:
        DataFrame with embeddings added
    """
    console.print("[blue]Generating molecular embeddings...[/blue]")
    
    if compounds_df.empty:
        console.print("[yellow]No compounds to embed[/yellow]")
        return compounds_df
    
    # Create embedder
    provider = config.get("provider", "mock")
    embedder = create_molecular_embedder(provider, config, credentials)
    
    console.print(f"[blue]Using {provider} embedder: {embedder.model_name}[/blue]")
    console.print(f"[blue]Embedding dimension: {embedder.get_embedding_dimension()}[/blue]")
    
    # Generate embeddings in batches
    batch_size = config.get("batch_size", 32)
    smiles_list = compounds_df["smiles"].tolist()
    embeddings = []
    
    for i in track(
        range(0, len(smiles_list), batch_size),
        description="Generating embeddings..."
    ):
        batch_smiles = smiles_list[i:i + batch_size]
        batch_embeddings = embedder.embed_batch(batch_smiles)
        embeddings.extend(batch_embeddings)
    
    # Add embeddings to DataFrame
    compounds_df = compounds_df.copy()
    compounds_df["embedding"] = embeddings
    
    console.print(f"[green]Generated {len(embeddings)} molecular embeddings[/green]")
    
    return compounds_df


def export_molecular_embeddings_to_jsonl(
    embeddings_df: pd.DataFrame,
    output_path: str
) -> str:
    """
    Export molecular embeddings to JSONL format.
    
    Each line contains:
    - compound_id: Database ID of the compound
    - drug_id: Database ID of the drug
    - name: Compound name
    - smiles: SMILES string
    - embedding: Vector representation
    - metadata: Additional compound/drug information
    
    Args:
        embeddings_df: DataFrame with embeddings
        output_path: Path to output JSONL file
        
    Returns:
        Path to the output file
    """
    console.print(f"[blue]Exporting molecular embeddings to {output_path}...[/blue]")
    
    if embeddings_df.empty:
        console.print("[yellow]No embeddings to export[/yellow]")
        # Create empty file
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).touch()
        return output_path
    
    # Create output directory
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    
    # Write JSONL
    with open(output_path, "w") as f:
        for _, row in embeddings_df.iterrows():
            record = {
                "compound_id": int(row["compound_id"]),
                "drug_id": int(row["drug_id"]),
                "name": row["name"],
                "smiles": row["smiles"],
                "embedding": row["embedding"],
                "metadata": {
                    "pubchem_cid": row.get("pubchem_cid"),
                    "ndc_code": row.get("ndc_code"),
                    "brand_name": row.get("brand_name"),
                    "generic_name": row.get("generic_name"),
                }
            }
            f.write(json.dumps(record) + "\n")
    
    console.print(f"[green]Exported {len(embeddings_df)} embeddings to {output_path}[/green]")
    
    return output_path

