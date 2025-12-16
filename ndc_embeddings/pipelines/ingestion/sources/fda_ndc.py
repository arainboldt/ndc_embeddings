"""FDA NDC data source parser."""

from typing import Any, Dict, List
import pandas as pd
from rich.console import Console

console = Console()


def parse_fda_ndc_data(raw_data: Dict[str, Any]) -> pd.DataFrame:
    """
    Parse raw FDA NDC JSON data into a structured DataFrame.
    
    The FDA NDC data structure (from https://open.fda.gov/fields/drugndc.yaml):
    - results: list of drug records
    - Each record contains product and packaging information
    
    Args:
        raw_data: Raw JSON data from FDA NDC API
        
    Returns:
        DataFrame with parsed drug records
    """
    console.print("[blue]Parsing FDA NDC data...[/blue]")
    
    # Extract results list
    results = raw_data.get('results', [])
    
    if not results:
        console.print("[yellow]Warning: No results found in FDA NDC data[/yellow]")
        return pd.DataFrame()
    
    parsed_records = []
    
    for record in results:
        # Extract basic product information
        product_ndc = record.get('product_ndc', '')
        
        # Handle packaging information (multiple packages per product)
        packaging = record.get('packaging', [])
        
        if packaging:
            # Create a record for each package
            for pkg in packaging:
                parsed_record = _extract_drug_info(record, pkg.get('package_ndc', product_ndc))
                parsed_records.append(parsed_record)
        else:
            # No packaging info, use product NDC
            parsed_record = _extract_drug_info(record, product_ndc)
            parsed_records.append(parsed_record)
    
    # Convert to DataFrame
    df = pd.DataFrame(parsed_records)
    
    console.print(f"[green]Parsed {len(df)} drug records from FDA NDC data[/green]")
    
    return df


def _extract_drug_info(record: Dict[str, Any], ndc_code: str) -> Dict[str, Any]:
    """
    Extract drug information from a single FDA NDC record.
    
    Args:
        record: Single drug record from FDA NDC data
        ndc_code: NDC code (package or product level)
        
    Returns:
        Dictionary with extracted drug information
    """
    # Get brand name (proprietary name)
    brand_name_list = record.get('brand_name', [])
    brand_name = brand_name_list[0] if isinstance(brand_name_list, list) and brand_name_list else str(brand_name_list) if brand_name_list else None
    
    # Get generic name
    generic_name_list = record.get('generic_name', [])
    generic_name = generic_name_list[0] if isinstance(generic_name_list, list) and generic_name_list else str(generic_name_list) if generic_name_list else None
    
    # Get route (e.g., ORAL, INTRAVENOUS)
    route_list = record.get('route', [])
    route = ', '.join(route_list) if isinstance(route_list, list) else str(route_list) if route_list else None
    
    # Get dosage form (e.g., TABLET, CAPSULE)
    dosage_form = record.get('dosage_form', None)
    
    # Get product type (e.g., HUMAN PRESCRIPTION DRUG)
    product_type = record.get('product_type', None)
    
    # Get labeler information
    labeler_name = record.get('labeler_name', None)
    
    # Get marketing information
    marketing_category = record.get('marketing_category', None)
    
    # Get marketing dates
    marketing_start_date = None
    marketing_end_date = None
    
    if 'marketing_start_date' in record:
        marketing_start_date = record['marketing_start_date']
    
    if 'marketing_end_date' in record:
        marketing_end_date = record['marketing_end_date']
    
    return {
        'ndc_code': ndc_code,
        'product_ndc': record.get('product_ndc', None),
        'brand_name': brand_name,
        'generic_name': generic_name,
        'product_type': product_type,
        'route': route,
        'dosage_form': dosage_form,
        'labeler_name': labeler_name,
        'marketing_category': marketing_category,
        'marketing_start_date': marketing_start_date,
        'marketing_end_date': marketing_end_date,
    }


def extract_active_ingredients(record: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Extract active ingredient information from an FDA NDC record.
    
    Args:
        record: Single drug record from FDA NDC data
        
    Returns:
        List of active ingredient dictionaries
    """
    active_ingredients = []
    
    # Get active ingredients list
    ingredients = record.get('active_ingredients', [])
    
    for ingredient in ingredients:
        active_ingredients.append({
            'name': ingredient.get('name', ''),
            'strength': ingredient.get('strength', ''),
        })
    
    return active_ingredients


def download_and_extract_fda_ndc(url: str, zip_path: str, extract_dir: str) -> str:
    """
    Download and extract FDA NDC data.
    
    Args:
        url: URL to download from
        zip_path: Path to save the ZIP file
        extract_dir: Directory to extract to
        
    Returns:
        Path to the extracted JSON file
    """
    from ndc_embeddings.pipelines.ingestion.nodes import download_file, extract_zip
    
    # Download
    download_file(url, zip_path)
    
    # Extract
    extract_zip(zip_path, extract_dir)
    
    # Return path to JSON file
    import os
    json_files = [f for f in os.listdir(extract_dir) if f.endswith('.json')]
    
    if not json_files:
        raise FileNotFoundError(f"No JSON file found in {extract_dir}")
    
    return os.path.join(extract_dir, json_files[0])


def load_and_parse_fda_ndc(json_path: str) -> pd.DataFrame:
    """
    Load and parse FDA NDC JSON data.
    
    Args:
        json_path: Path to the FDA NDC JSON file
        
    Returns:
        DataFrame with parsed drug records
    """
    from ndc_embeddings.pipelines.ingestion.nodes import load_json_file
    
    # Load JSON
    raw_data = load_json_file(json_path)
    
    # Parse
    return parse_fda_ndc_data(raw_data)

