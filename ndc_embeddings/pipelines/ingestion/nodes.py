"""Generic ingestion nodes for data pipelines."""

import json
import zipfile
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import requests
from rich.console import Console
from rich.progress import track

from ndc_embeddings.database.operations import DatabaseManager, bulk_insert_drugs

console = Console()


def download_file(url: str, output_path: str) -> str:
    """
    Download a file from a URL.
    
    Args:
        url: URL to download from
        output_path: Path to save the file
        
    Returns:
        Path to the downloaded file
    """
    console.print(f"[blue]Downloading from {url}...[/blue]")
    
    # Create parent directory if it doesn't exist
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    
    # Download the file
    response = requests.get(url, stream=True)
    response.raise_for_status()
    
    # Save to disk
    with open(output_path, 'wb') as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)
    
    console.print(f"[green]Downloaded to {output_path}[/green]")
    return output_path


def extract_zip(zip_path: str, extract_to: str) -> str:
    """
    Extract a ZIP file.
    
    Args:
        zip_path: Path to the ZIP file
        extract_to: Directory to extract to
        
    Returns:
        Path to the extracted directory
    """
    console.print(f"[blue]Extracting {zip_path}...[/blue]")
    
    # Create extraction directory
    extract_dir = Path(extract_to)
    extract_dir.mkdir(parents=True, exist_ok=True)
    
    # Extract the ZIP file
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(extract_dir)
    
    console.print(f"[green]Extracted to {extract_to}[/green]")
    return str(extract_dir)


def load_json_file(json_path: str) -> Dict[str, Any]:
    """
    Load a JSON file.
    
    Args:
        json_path: Path to the JSON file
        
    Returns:
        Parsed JSON data
    """
    console.print(f"[blue]Loading JSON from {json_path}...[/blue]")
    
    with open(json_path, 'r') as f:
        data = json.load(f)
    
    console.print(f"[green]Loaded JSON data[/green]")
    return data


def save_to_database(data: pd.DataFrame, db_manager: DatabaseManager) -> int:
    """
    Save parsed data to the database.
    
    Args:
        data: DataFrame with parsed drug records
        db_manager: Database manager instance
        
    Returns:
        Number of records inserted
    """
    console.print(f"[blue]Saving {len(data)} records to database...[/blue]")
    
    # Convert DataFrame to list of dicts
    records = data.to_dict('records')
    
    # Insert into database
    with db_manager.get_session() as session:
        count = bulk_insert_drugs(session, records)
    
    console.print(f"[green]Inserted {count} new records[/green]")
    return count


def log_ingestion_stats(data: pd.DataFrame) -> None:
    """
    Log statistics about ingested data.
    
    Args:
        data: DataFrame with ingested data
    """
    console.print("\n[bold cyan]Ingestion Statistics:[/bold cyan]")
    console.print(f"  Total records: {len(data)}")
    console.print(f"  Unique NDC codes: {data['ndc_code'].nunique() if 'ndc_code' in data.columns else 'N/A'}")
    console.print(f"  Columns: {', '.join(data.columns.tolist())}")
    console.print()


def save_indications_to_database(data: pd.DataFrame, db_manager: DatabaseManager) -> int:
    """
    Save parsed indication data to the database.
    
    Args:
        data: DataFrame with parsed indication records
        db_manager: Database manager instance
        
    Returns:
        Number of records inserted
    """
    from ndc_embeddings.database.operations import bulk_upsert_indications
    
    console.print(f"[blue]Saving {len(data)} indication records to database...[/blue]")
    
    # Convert DataFrame to list of dicts
    records = data.to_dict('records')
    
    # Insert into database
    with db_manager.get_session() as session:
        count = bulk_upsert_indications(session, records)
    
    console.print(f"[green]Inserted/updated {count} indication records[/green]")
    return count


def save_contraindications_to_database(data: pd.DataFrame, db_manager: DatabaseManager) -> int:
    """
    Save parsed contraindication data to the database.
    
    Args:
        data: DataFrame with parsed contraindication records
        db_manager: Database manager instance
        
    Returns:
        Number of records inserted
    """
    from ndc_embeddings.database.operations import bulk_upsert_contraindications
    
    console.print(f"[blue]Saving {len(data)} contraindication records to database...[/blue]")
    
    # Convert DataFrame to list of dicts
    records = data.to_dict('records')
    
    # Insert into database
    with db_manager.get_session() as session:
        count = bulk_upsert_contraindications(session, records)
    
    console.print(f"[green]Inserted/updated {count} contraindication records[/green]")
    return count


def save_chembl_targets_to_database(data: pd.DataFrame, db_manager: DatabaseManager) -> int:
    """
    Save ChEMBL target data to the database.
    
    Args:
        data: DataFrame with ChEMBL target records
        db_manager: Database manager instance
        
    Returns:
        Number of records inserted/updated
    """
    from ndc_embeddings.database.operations import bulk_upsert_chembl_targets
    
    console.print(f"[blue]Saving {len(data)} ChEMBL target records to database...[/blue]")
    
    # Convert DataFrame to list of dicts
    records = data.to_dict('records')
    
    # Insert into database
    with db_manager.get_session() as session:
        count = bulk_upsert_chembl_targets(session, records)
    
    console.print(f"[green]Inserted/updated {count} ChEMBL target records[/green]")
    return count


def save_bioactivities_to_database(data: pd.DataFrame, db_manager: DatabaseManager) -> int:
    """
    Save bioactivity data to the database.
    
    Args:
        data: DataFrame with bioactivity records
        db_manager: Database manager instance
        
    Returns:
        Number of records inserted
    """
    from ndc_embeddings.database.operations import bulk_insert_bioactivities
    
    console.print(f"[blue]Saving {len(data)} bioactivity records to database...[/blue]")
    
    # Convert DataFrame to list of dicts
    records = data.to_dict('records')
    
    # Insert into database
    with db_manager.get_session() as session:
        count = bulk_insert_bioactivities(session, records)
    
    console.print(f"[green]Inserted {count} bioactivity records[/green]")
    return count


def save_mechanisms_from_chembl_to_database(data: pd.DataFrame, db_manager: DatabaseManager) -> int:
    """
    Save ChEMBL mechanism of action data to the database.
    
    Args:
        data: DataFrame with mechanism records from ChEMBL
        db_manager: Database manager instance
        
    Returns:
        Number of records inserted/updated
    """
    from ndc_embeddings.database.operations import bulk_upsert_mechanisms_from_chembl
    
    console.print(f"[blue]Saving {len(data)} ChEMBL mechanism records to database...[/blue]")
    
    # Convert DataFrame to list of dicts
    records = data.to_dict('records')
    
    # Insert into database
    with db_manager.get_session() as session:
        count = bulk_upsert_mechanisms_from_chembl(session, records)
    
    console.print(f"[green]Inserted/updated {count} ChEMBL mechanism records[/green]")
    return count

