"""PubChem data source for chemical structures and SMILES."""

import time
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass

import pandas as pd
import requests
from rich.console import Console
from rich.progress import track

console = Console()


@dataclass
class PubChemConfig:
    """Configuration for PubChem API client."""
    
    batch_size: int = 100
    rate_limit: int = 5  # requests per second
    retry_attempts: int = 3
    retry_delay: int = 1  # seconds
    timeout: int = 10
    user_agent: str = "ndc-embeddings/0.1.0"


class PubChemClient:
    """
    Client for interacting with PubChem PUG-REST API.
    
    Implements rate limiting to comply with PubChem usage policies:
    - Maximum 5 requests per second
    - Maximum 400 requests per minute
    """
    
    BASE_URL = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
    
    def __init__(self, config: Optional[PubChemConfig] = None):
        """
        Initialize PubChem client.
        
        Args:
            config: Client configuration
        """
        self.config = config or PubChemConfig()
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": self.config.user_agent,
            "Accept": "application/json",
        })
        
        # Rate limiting state
        self._last_request_time = 0.0
        self._request_count = 0
        self._minute_start = time.time()
    
    def _rate_limit(self):
        """Enforce rate limits before making requests."""
        current_time = time.time()
        
        # Reset minute counter if needed
        if current_time - self._minute_start >= 60:
            self._request_count = 0
            self._minute_start = current_time
        
        # Check minute limit (400 requests per minute)
        if self._request_count >= 400:
            sleep_time = 60 - (current_time - self._minute_start)
            if sleep_time > 0:
                console.print(f"[yellow]Rate limit: sleeping {sleep_time:.1f}s[/yellow]")
                time.sleep(sleep_time)
            self._request_count = 0
            self._minute_start = time.time()
        
        # Check per-second limit (5 requests per second)
        time_since_last = current_time - self._last_request_time
        min_interval = 1.0 / self.config.rate_limit
        
        if time_since_last < min_interval:
            sleep_time = min_interval - time_since_last
            time.sleep(sleep_time)
        
        self._last_request_time = time.time()
        self._request_count += 1
    
    def _make_request(self, url: str, params: Optional[Dict] = None) -> Optional[Dict]:
        """
        Make a rate-limited request to PubChem API.
        
        Args:
            url: Full URL to request
            params: Query parameters
            
        Returns:
            JSON response or None if failed
        """
        for attempt in range(self.config.retry_attempts):
            try:
                self._rate_limit()
                
                response = self.session.get(
                    url,
                    params=params,
                    timeout=self.config.timeout
                )
                
                if response.status_code == 200:
                    return response.json()
                elif response.status_code == 404:
                    # Not found is expected for some queries
                    return None
                elif response.status_code == 503:
                    # Service temporarily unavailable, retry with backoff
                    wait_time = self.config.retry_delay * (2 ** attempt)
                    console.print(f"[yellow]PubChem service unavailable, retrying in {wait_time}s[/yellow]")
                    time.sleep(wait_time)
                    continue
                else:
                    console.print(f"[yellow]PubChem API error {response.status_code}: {response.text}[/yellow]")
                    return None
                    
            except requests.exceptions.Timeout:
                console.print(f"[yellow]Request timeout (attempt {attempt + 1}/{self.config.retry_attempts})[/yellow]")
                if attempt < self.config.retry_attempts - 1:
                    time.sleep(self.config.retry_delay)
            except requests.exceptions.RequestException as e:
                console.print(f"[yellow]Request error: {e}[/yellow]")
                return None
        
        return None
    
    def search_by_name(self, name: str) -> List[int]:
        """
        Search for compounds by name.
        
        Args:
            name: Compound name to search for
            
        Returns:
            List of matching PubChem CIDs
        """
        url = f"{self.BASE_URL}/compound/name/{requests.utils.quote(name)}/cids/JSON"
        
        result = self._make_request(url)
        
        if result and "IdentifierList" in result:
            cids = result["IdentifierList"].get("CID", [])
            return cids
        
        return []
    
    def get_compound_properties(self, cid: int) -> Optional[Dict[str, Any]]:
        """
        Get compound properties by CID.
        
        Retrieves: SMILES, InChI, InChI Key, molecular formula, molecular weight
        
        Args:
            cid: PubChem Compound ID
            
        Returns:
            Dictionary with compound properties or None if not found
        """
        properties = [
            "CanonicalSMILES",
            "InChI",
            "InChIKey",
            "MolecularFormula",
            "MolecularWeight",
            "IUPACName",
        ]
        
        url = f"{self.BASE_URL}/compound/cid/{cid}/property/{','.join(properties)}/JSON"
        
        result = self._make_request(url)
        
        if result and "PropertyTable" in result:
            properties_list = result["PropertyTable"].get("Properties", [])
            if properties_list:
                return properties_list[0]
        
        return None
    
    def get_compound_synonyms(self, cid: int, limit: int = 10) -> List[str]:
        """
        Get synonyms for a compound.
        
        Args:
            cid: PubChem Compound ID
            limit: Maximum number of synonyms to return
            
        Returns:
            List of synonym strings
        """
        url = f"{self.BASE_URL}/compound/cid/{cid}/synonyms/JSON"
        
        result = self._make_request(url)
        
        if result and "InformationList" in result:
            info_list = result["InformationList"].get("Information", [])
            if info_list and "Synonym" in info_list[0]:
                synonyms = info_list[0]["Synonym"]
                return synonyms[:limit]
        
        return []
    
    def get_compounds_batch(self, cids: List[int]) -> List[Dict[str, Any]]:
        """
        Get properties for multiple compounds in a batch.
        
        Args:
            cids: List of PubChem CIDs
            
        Returns:
            List of compound property dictionaries
        """
        if not cids:
            return []
        
        # PubChem can handle batches via POST, but for simplicity we'll
        # use a comma-separated list (works for reasonable batch sizes)
        cid_string = ",".join(str(cid) for cid in cids)
        
        properties = [
            "CanonicalSMILES",
            "InChI",
            "InChIKey",
            "MolecularFormula",
            "MolecularWeight",
            "IUPACName",
        ]
        
        url = f"{self.BASE_URL}/compound/cid/{cid_string}/property/{','.join(properties)}/JSON"
        
        result = self._make_request(url)
        
        if result and "PropertyTable" in result:
            return result["PropertyTable"].get("Properties", [])
        
        return []


def extract_unique_active_ingredients(db_manager) -> pd.DataFrame:
    """
    Extract unique active ingredient names from the drugs table.
    
    This queries the FDA NDC data that was previously ingested and
    extracts all unique active ingredient names.
    
    Args:
        db_manager: DatabaseManager instance
        
    Returns:
        DataFrame with columns: ingredient_name
    """
    from ndc_embeddings.database.operations import get_unique_active_ingredients
    
    console.print("[blue]Extracting unique active ingredients from database...[/blue]")
    
    with db_manager.get_session() as session:
        ingredients = get_unique_active_ingredients(session)
    
    # Convert to DataFrame
    df = pd.DataFrame(ingredients, columns=["ingredient_name"])
    
    console.print(f"[green]Found {len(df)} unique active ingredients[/green]")
    
    return df


def lookup_pubchem_cids(ingredients_df: pd.DataFrame, config: Dict[str, Any]) -> pd.DataFrame:
    """
    Look up PubChem CIDs for active ingredients by name.
    
    Args:
        ingredients_df: DataFrame with ingredient_name column
        config: Configuration dictionary
        
    Returns:
        DataFrame with columns: ingredient_name, cid, match_type
    """
    console.print("[blue]Looking up PubChem CIDs for active ingredients...[/blue]")
    
    pubchem_config = PubChemConfig(**config)
    client = PubChemClient(pubchem_config)
    
    results = []
    
    for ingredient_name in track(
        ingredients_df["ingredient_name"].tolist(),
        description="Searching PubChem..."
    ):
        # Search by name
        cids = client.search_by_name(ingredient_name)
        
        if cids:
            if len(cids) == 1:
                # Exact match
                results.append({
                    "ingredient_name": ingredient_name,
                    "cid": cids[0],
                    "match_type": "exact",
                    "match_count": 1,
                })
            else:
                # Multiple matches - we'll take the first one but flag it
                # In a production system, you'd want disambiguation logic here
                results.append({
                    "ingredient_name": ingredient_name,
                    "cid": cids[0],
                    "match_type": "ambiguous",
                    "match_count": len(cids),
                })
        else:
            # No match found
            results.append({
                "ingredient_name": ingredient_name,
                "cid": None,
                "match_type": "not_found",
                "match_count": 0,
            })
    
    df = pd.DataFrame(results)
    
    found_count = df["cid"].notna().sum()
    console.print(f"[green]Found CIDs for {found_count}/{len(df)} ingredients[/green]")
    console.print(f"  Exact matches: {(df['match_type'] == 'exact').sum()}")
    console.print(f"  Ambiguous matches: {(df['match_type'] == 'ambiguous').sum()}")
    console.print(f"  Not found: {(df['match_type'] == 'not_found').sum()}")
    
    return df


def fetch_chemical_structures(cids_df: pd.DataFrame, config: Dict[str, Any]) -> pd.DataFrame:
    """
    Fetch chemical structures and properties for CIDs.
    
    Args:
        cids_df: DataFrame with cid column
        config: Configuration dictionary
        
    Returns:
        DataFrame with compound properties including SMILES
    """
    console.print("[blue]Fetching chemical structures from PubChem...[/blue]")
    
    # Filter to only CIDs that were found
    valid_cids_df = cids_df[cids_df["cid"].notna()].copy()
    
    if valid_cids_df.empty:
        console.print("[yellow]No valid CIDs to fetch[/yellow]")
        return pd.DataFrame()
    
    pubchem_config = PubChemConfig(**config)
    client = PubChemClient(pubchem_config)
    
    compounds = []
    
    # Process in batches
    batch_size = pubchem_config.batch_size
    cids = valid_cids_df["cid"].astype(int).tolist()
    
    for i in track(
        range(0, len(cids), batch_size),
        description="Fetching compound data..."
    ):
        batch_cids = cids[i:i + batch_size]
        batch_compounds = client.get_compounds_batch(batch_cids)
        compounds.extend(batch_compounds)
    
    if not compounds:
        console.print("[yellow]No compound data retrieved[/yellow]")
        return pd.DataFrame()
    
    # Convert to DataFrame
    compounds_df = pd.DataFrame(compounds)
    
    # Rename columns to match our schema
    column_mapping = {
        "CID": "pubchem_cid",
        "CanonicalSMILES": "smiles",
        "InChI": "inchi",
        "InChIKey": "inchi_key",
        "MolecularFormula": "molecular_formula",
        "MolecularWeight": "molecular_weight",
        "IUPACName": "iupac_name",
    }
    
    compounds_df = compounds_df.rename(columns=column_mapping)
    
    # Merge back with ingredient names
    compounds_df["pubchem_cid"] = compounds_df["pubchem_cid"].astype(int)
    valid_cids_df["cid"] = valid_cids_df["cid"].astype(int)
    
    result_df = valid_cids_df.merge(
        compounds_df,
        left_on="cid",
        right_on="pubchem_cid",
        how="left"
    )
    
    console.print(f"[green]Retrieved data for {len(compounds_df)} compounds[/green]")
    
    return result_df


def save_active_compounds_to_database(
    compounds_df: pd.DataFrame,
    db_manager
) -> int:
    """
    Save active compounds with SMILES to the database.
    
    Links compounds to drugs via ingredient name matching.
    
    Args:
        compounds_df: DataFrame with compound data
        db_manager: DatabaseManager instance
        
    Returns:
        Number of compound records created/updated
    """
    from ndc_embeddings.database.operations import bulk_upsert_active_compounds
    
    console.print("[blue]Saving active compounds to database...[/blue]")
    
    # Filter to only compounds with valid SMILES
    valid_df = compounds_df[compounds_df["smiles"].notna()].copy()
    
    if valid_df.empty:
        console.print("[yellow]No valid compounds to save[/yellow]")
        return 0
    
    # Convert to list of dicts
    compounds = valid_df.to_dict("records")
    
    with db_manager.get_session() as session:
        count = bulk_upsert_active_compounds(session, compounds)
    
    console.print(f"[green]Saved {count} active compounds[/green]")
    
    return count

