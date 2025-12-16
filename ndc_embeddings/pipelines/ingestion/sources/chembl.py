"""ChEMBL data source for target data, bioactivity, and mechanisms."""

import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set

import pandas as pd
import requests
from chembl_webresource_client.new_client import new_client
from rich.console import Console
from rich.progress import Progress, track

console = Console()


@dataclass
class RxNormConfig:
    """Configuration for RxNorm API client."""
    
    base_url: str = "https://rxnav.nlm.nih.gov/REST/"
    rate_limit: int = 20  # requests per second
    timeout: int = 10
    retry_attempts: int = 3
    retry_delay: int = 1  # seconds


@dataclass
class ChEMBLConfig:
    """Configuration for ChEMBL API access."""
    
    api_base_url: str = "https://www.ebi.ac.uk/chembl/api/data"
    rate_limit: int = 10  # requests per second
    timeout: int = 30
    retry_attempts: int = 3
    batch_size: int = 50
    target_organism: str = "Homo sapiens"
    min_pchembl_value: Optional[float] = None
    activity_types: List[str] = None
    max_drugs_to_process: Optional[int] = None
    max_activities_per_drug: int = 100
    
    def __post_init__(self):
        if self.activity_types is None:
            self.activity_types = ["IC50", "EC50", "Ki", "Kd"]


class RxNormClient:
    """
    Client for interacting with RxNorm API to map NDC codes to drug ingredients.
    
    Implements rate limiting to comply with NLM usage policies.
    """
    
    def __init__(self, config: Optional[RxNormConfig] = None):
        """
        Initialize RxNorm client.
        
        Args:
            config: Client configuration
        """
        self.config = config or RxNormConfig()
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/json",
        })
        
        # Rate limiting state
        self._last_request_time = 0.0
    
    def _rate_limit(self):
        """Enforce rate limits before making requests."""
        current_time = time.time()
        time_since_last = current_time - self._last_request_time
        min_interval = 1.0 / self.config.rate_limit
        
        if time_since_last < min_interval:
            sleep_time = min_interval - time_since_last
            time.sleep(sleep_time)
        
        self._last_request_time = time.time()
    
    def _make_request(self, url: str, params: Optional[Dict] = None) -> Optional[Dict]:
        """
        Make a rate-limited request to RxNorm API.
        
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
                else:
                    console.print(f"[yellow]RxNorm API error {response.status_code}[/yellow]")
                    return None
                    
            except requests.exceptions.Timeout:
                if attempt < self.config.retry_attempts - 1:
                    time.sleep(self.config.retry_delay)
            except requests.exceptions.RequestException as e:
                console.print(f"[yellow]RxNorm request error: {e}[/yellow]")
                return None
        
        return None
    
    def ndc_to_rxcui(self, ndc_code: str) -> Optional[str]:
        """
        Map an NDC code to an RxCUI.
        
        Args:
            ndc_code: NDC code (with or without hyphens)
            
        Returns:
            RxCUI or None if not found
        """
        # Remove hyphens from NDC code
        ndc_normalized = ndc_code.replace("-", "")
        
        url = f"{self.config.base_url}rxcui"
        params = {
            "idtype": "NDC",
            "id": ndc_normalized
        }
        
        result = self._make_request(url, params)
        
        if result and "idGroup" in result:
            rxcui_list = result["idGroup"].get("rxnormId", [])
            if rxcui_list:
                # Return the first RxCUI if multiple are found
                return rxcui_list[0] if isinstance(rxcui_list, list) else rxcui_list
        
        return None
    
    def rxcui_to_ingredient(self, rxcui: str) -> Optional[str]:
        """
        Map an RxCUI to its primary active ingredient name.
        
        Args:
            rxcui: RxCUI identifier
            
        Returns:
            Ingredient name or None if not found
        """
        url = f"{self.config.base_url}rxcui/{rxcui}/related"
        params = {"tty": "IN"}  # Get ingredient (IN) type
        
        result = self._make_request(url, params)
        
        if result and "relatedGroup" in result:
            concept_group = result["relatedGroup"].get("conceptGroup", [])
            
            for group in concept_group:
                concept_properties = group.get("conceptProperties", [])
                if concept_properties:
                    # Return the first ingredient name
                    return concept_properties[0].get("name")
        
        # Try alternate approach - get all related concepts
        url = f"{self.config.base_url}rxcui/{rxcui}/allrelated"
        result = self._make_request(url)
        
        if result and "allRelatedGroup" in result:
            concept_group = result["allRelatedGroup"].get("conceptGroup", [])
            
            # Look for IN (Ingredient) or SCD (Semantic Clinical Drug) concepts
            for group in concept_group:
                tty = group.get("tty")
                if tty in ["IN", "SCD", "SBD"]:
                    concept_properties = group.get("conceptProperties", [])
                    if concept_properties:
                        return concept_properties[0].get("name")
        
        return None
    
    def ndc_to_ingredient(self, ndc_code: str) -> Optional[str]:
        """
        Map an NDC code directly to its primary ingredient name.
        
        This is a convenience method that chains ndc_to_rxcui and rxcui_to_ingredient.
        
        Args:
            ndc_code: NDC code
            
        Returns:
            Ingredient name or None if not found
        """
        rxcui = self.ndc_to_rxcui(ndc_code)
        if not rxcui:
            return None
        
        return self.rxcui_to_ingredient(rxcui)


class ChEMBLClient:
    """
    Client for interacting with ChEMBL API and web resource client.
    
    Uses the official chembl_webresource_client for most operations.
    """
    
    def __init__(self, config: Optional[ChEMBLConfig] = None):
        """
        Initialize ChEMBL client.
        
        Args:
            config: Client configuration
        """
        self.config = config or ChEMBLConfig()
        
        # Initialize ChEMBL web resource clients
        self.molecule_client = new_client.molecule
        self.activity_client = new_client.activity
        self.mechanism_client = new_client.mechanism
        self.drug_indication_client = new_client.drug_indication
        self.target_client = new_client.target
        
        # Rate limiting state
        self._last_request_time = 0.0
    
    def _rate_limit(self):
        """Enforce rate limits before making requests."""
        current_time = time.time()
        time_since_last = current_time - self._last_request_time
        min_interval = 1.0 / self.config.rate_limit
        
        if time_since_last < min_interval:
            sleep_time = min_interval - time_since_last
            time.sleep(sleep_time)
        
        self._last_request_time = time.time()
    
    def search_molecule_by_name(self, name: str) -> Optional[str]:
        """
        Search for a molecule by name and return its ChEMBL ID.
        
        Args:
            name: Drug or compound name
            
        Returns:
            ChEMBL molecule ID or None if not found
        """
        self._rate_limit()
        
        try:
            results = self.molecule_client.search(name)
            if results:
                # Return the first result's ChEMBL ID
                return results[0].get('molecule_chembl_id')
        except Exception as e:
            console.print(f"[yellow]ChEMBL search error for '{name}': {e}[/yellow]")
        
        return None
    
    def search_molecule_by_smiles(self, smiles: str, similarity: float = 90) -> Optional[str]:
        """
        Search for a molecule by SMILES with similarity threshold.
        
        Args:
            smiles: SMILES string
            similarity: Similarity threshold (0-100)
            
        Returns:
            ChEMBL molecule ID or None if not found
        """
        self._rate_limit()
        
        try:
            results = self.molecule_client.filter(
                molecule_structures__canonical_smiles__flexmatch=smiles
            ).only(['molecule_chembl_id'])
            
            if results:
                return results[0]['molecule_chembl_id']
        except Exception as e:
            console.print(f"[yellow]ChEMBL SMILES search error: {e}[/yellow]")
        
        return None
    
    def get_mechanisms(self, chembl_id: str) -> List[Dict[str, Any]]:
        """
        Get mechanism of action data for a ChEMBL molecule.
        
        Args:
            chembl_id: ChEMBL molecule ID
            
        Returns:
            List of mechanism dictionaries
        """
        self._rate_limit()
        
        try:
            mechanisms = self.mechanism_client.filter(
                molecule_chembl_id=chembl_id
            )
            return list(mechanisms) if mechanisms else []
        except Exception as e:
            console.print(f"[yellow]ChEMBL mechanisms error for {chembl_id}: {e}[/yellow]")
            return []
    
    def get_drug_indications(self, chembl_id: str) -> List[Dict[str, Any]]:
        """
        Get approved drug indications for a ChEMBL molecule.
        
        Args:
            chembl_id: ChEMBL molecule ID
            
        Returns:
            List of indication dictionaries
        """
        self._rate_limit()
        
        try:
            indications = self.drug_indication_client.filter(
                molecule_chembl_id=chembl_id
            )
            return list(indications) if indications else []
        except Exception as e:
            console.print(f"[yellow]ChEMBL indications error for {chembl_id}: {e}[/yellow]")
            return []
    
    def get_bioactivities(
        self,
        chembl_id: str,
        organism: Optional[str] = None,
        activity_types: Optional[List[str]] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get bioactivity data for a ChEMBL molecule.
        
        Args:
            chembl_id: ChEMBL molecule ID
            organism: Filter by target organism (e.g., "Homo sapiens")
            activity_types: Filter by activity types (e.g., ["IC50", "Ki"])
            limit: Maximum number of activities to return
            
        Returns:
            List of bioactivity dictionaries
        """
        self._rate_limit()
        
        try:
            # Start with basic filter
            query = self.activity_client.filter(molecule_chembl_id=chembl_id)
            
            # Add organism filter
            if organism or self.config.target_organism:
                query = query.filter(target_organism=organism or self.config.target_organism)
            
            # Add activity type filter
            types = activity_types or self.config.activity_types
            if types:
                query = query.filter(standard_type__in=types)
            
            # Add pChEMBL filter if configured
            if self.config.min_pchembl_value:
                query = query.filter(pchembl_value__gte=self.config.min_pchembl_value)
            
            # Apply limit
            if limit or self.config.max_activities_per_drug:
                activities = list(query[:limit or self.config.max_activities_per_drug])
            else:
                activities = list(query)
            
            return activities if activities else []
        except Exception as e:
            console.print(f"[yellow]ChEMBL bioactivities error for {chembl_id}: {e}[/yellow]")
            return []
    
    def get_target(self, target_chembl_id: str) -> Optional[Dict[str, Any]]:
        """
        Get target information by ChEMBL target ID.
        
        Args:
            target_chembl_id: ChEMBL target ID
            
        Returns:
            Target dictionary or None if not found
        """
        self._rate_limit()
        
        try:
            targets = self.target_client.filter(target_chembl_id=target_chembl_id)
            if targets:
                return list(targets)[0]
        except Exception as e:
            console.print(f"[yellow]ChEMBL target error for {target_chembl_id}: {e}[/yellow]")
        
        return None


def load_drugs_and_compounds_for_mapping(db_manager) -> pd.DataFrame:
    """
    Load drugs with their active compounds from the database for ChEMBL mapping.
    
    Args:
        db_manager: DatabaseManager instance
        
    Returns:
        DataFrame with columns: drug_id, ndc_code, compound_id, ingredient_name,
                                pubchem_cid, smiles, inchi_key, existing_chembl_id
    """
    from ndc_embeddings.database.operations import get_drugs_with_active_compounds
    
    console.print("[blue]Loading drugs and compounds for ChEMBL mapping...[/blue]")
    
    with db_manager.get_session() as session:
        drugs = get_drugs_with_active_compounds(session)
    
    # Build DataFrame
    records = []
    for drug in drugs:
        for compound in drug.active_compounds:
            records.append({
                "drug_id": drug.id,
                "ndc_code": drug.ndc_code,
                "compound_id": compound.id,
                "ingredient_name": compound.name,
                "pubchem_cid": compound.pubchem_cid,
                "smiles": compound.smiles,
                "inchi_key": compound.inchi_key,
                "existing_chembl_id": compound.chembl_id,
            })
    
    df = pd.DataFrame(records)
    
    console.print(f"[green]Loaded {len(df)} compound records from {len(drugs)} drugs[/green]")
    
    return df


def map_ndc_to_chembl_via_rxnorm(
    drugs_df: pd.DataFrame,
    config: Dict[str, Any]
) -> pd.DataFrame:
    """
    Map NDC codes to ChEMBL IDs via RxNorm and ChEMBL APIs.
    
    Process:
    1. NDC → RxCUI (RxNorm)
    2. RxCUI → Ingredient Name (RxNorm)
    3. Ingredient Name → ChEMBL ID (ChEMBL)
    
    Args:
        drugs_df: DataFrame with drug and compound information
        config: Configuration dictionary with rxnorm settings
        
    Returns:
        DataFrame with columns: drug_id, ndc_code, ingredient_name, rxcui,
                                chembl_id, mapping_method, mapping_status
    """
    console.print("[blue]Mapping NDC codes to ChEMBL IDs via RxNorm...[/blue]")
    
    rxnorm_config = RxNormConfig(**config)
    rxnorm_client = RxNormClient(rxnorm_config)
    chembl_client = ChEMBLClient()
    
    # Get unique NDC codes
    unique_ndcs = drugs_df[["drug_id", "ndc_code", "ingredient_name"]].drop_duplicates(subset=["ndc_code"])
    
    results = []
    
    for _, row in track(
        unique_ndcs.iterrows(),
        total=len(unique_ndcs),
        description="Mapping via RxNorm..."
    ):
        ndc_code = row["ndc_code"]
        drug_id = row["drug_id"]
        db_ingredient_name = row["ingredient_name"]
        
        # Step 1: NDC → RxCUI
        rxcui = rxnorm_client.ndc_to_rxcui(ndc_code)
        
        if not rxcui:
            results.append({
                "drug_id": drug_id,
                "ndc_code": ndc_code,
                "ingredient_name": db_ingredient_name,
                "rxcui": None,
                "chembl_id": None,
                "mapping_method": "rxnorm",
                "mapping_status": "ndc_not_found"
            })
            continue
        
        # Step 2: RxCUI → Ingredient Name
        ingredient_name = rxnorm_client.rxcui_to_ingredient(rxcui)
        
        if not ingredient_name:
            results.append({
                "drug_id": drug_id,
                "ndc_code": ndc_code,
                "ingredient_name": db_ingredient_name,
                "rxcui": rxcui,
                "chembl_id": None,
                "mapping_method": "rxnorm",
                "mapping_status": "ingredient_not_found"
            })
            continue
        
        # Step 3: Ingredient Name → ChEMBL ID
        chembl_id = chembl_client.search_molecule_by_name(ingredient_name)
        
        if chembl_id:
            results.append({
                "drug_id": drug_id,
                "ndc_code": ndc_code,
                "ingredient_name": ingredient_name,
                "rxcui": rxcui,
                "chembl_id": chembl_id,
                "mapping_method": "rxnorm",
                "mapping_status": "success"
            })
        else:
            results.append({
                "drug_id": drug_id,
                "ndc_code": ndc_code,
                "ingredient_name": ingredient_name,
                "rxcui": rxcui,
                "chembl_id": None,
                "mapping_method": "rxnorm",
                "mapping_status": "chembl_not_found"
            })
    
    df = pd.DataFrame(results)
    
    success_count = (df["mapping_status"] == "success").sum()
    console.print(f"[green]Mapped {success_count}/{len(df)} NDC codes to ChEMBL IDs[/green]")
    console.print(f"  NDC not in RxNorm: {(df['mapping_status'] == 'ndc_not_found').sum()}")
    console.print(f"  Ingredient not found: {(df['mapping_status'] == 'ingredient_not_found').sum()}")
    console.print(f"  ChEMBL not found: {(df['mapping_status'] == 'chembl_not_found').sum()}")
    
    return df


def search_chembl_by_compound_identifiers(
    compounds_df: pd.DataFrame,
    config: Dict[str, Any]
) -> pd.DataFrame:
    """
    Search ChEMBL for compounds using SMILES/InChIKey/names.
    
    This complements the RxNorm mapping by searching for compounds directly.
    
    Args:
        compounds_df: DataFrame with compound information
        config: Configuration dictionary
        
    Returns:
        DataFrame with columns: compound_id, chembl_id, match_type, confidence
    """
    console.print("[blue]Searching ChEMBL by compound identifiers...[/blue]")
    
    chembl_config = ChEMBLConfig(**config)
    chembl_client = ChEMBLClient(chembl_config)
    
    # Filter to compounds without existing ChEMBL IDs
    to_search = compounds_df[
        (compounds_df["existing_chembl_id"].isna()) &
        (compounds_df["smiles"].notna() | compounds_df["ingredient_name"].notna())
    ].copy()
    
    results = []
    
    for _, row in track(
        to_search.iterrows(),
        total=len(to_search),
        description="Searching ChEMBL..."
    ):
        compound_id = row["compound_id"]
        chembl_id = None
        match_type = None
        
        # Try SMILES search first (most specific)
        if pd.notna(row["smiles"]):
            chembl_id = chembl_client.search_molecule_by_smiles(row["smiles"])
            if chembl_id:
                match_type = "smiles"
        
        # Try name search if SMILES didn't work
        if not chembl_id and pd.notna(row["ingredient_name"]):
            chembl_id = chembl_client.search_molecule_by_name(row["ingredient_name"])
            if chembl_id:
                match_type = "name"
        
        if chembl_id:
            results.append({
                "compound_id": compound_id,
                "chembl_id": chembl_id,
                "match_type": match_type,
                "confidence": "high" if match_type == "smiles" else "medium"
            })
    
    df = pd.DataFrame(results)
    
    if not df.empty:
        console.print(f"[green]Found ChEMBL IDs for {len(df)} compounds[/green]")
        console.print(f"  SMILES matches: {(df['match_type'] == 'smiles').sum()}")
        console.print(f"  Name matches: {(df['match_type'] == 'name').sum()}")
    else:
        console.print("[yellow]No new ChEMBL IDs found[/yellow]")
    
    return df


def query_chembl_mechanisms(
    chembl_id_mapping: pd.DataFrame,
    config: Dict[str, Any]
) -> pd.DataFrame:
    """
    Query ChEMBL for mechanism of action data.
    
    Args:
        chembl_id_mapping: DataFrame with drug_id and chembl_id columns
        config: Configuration dictionary
        
    Returns:
        DataFrame with mechanism data
    """
    console.print("[blue]Querying ChEMBL for mechanisms of action...[/blue]")
    
    chembl_config = ChEMBLConfig(**config)
    chembl_client = ChEMBLClient(chembl_config)
    
    # Get unique ChEMBL IDs
    chembl_ids = chembl_id_mapping[chembl_id_mapping["chembl_id"].notna()]["chembl_id"].unique()
    
    results = []
    
    for chembl_id in track(chembl_ids, description="Fetching mechanisms..."):
        mechanisms = chembl_client.get_mechanisms(chembl_id)
        
        for mech in mechanisms:
            results.append({
                "molecule_chembl_id": chembl_id,
                "mechanism_of_action": mech.get("mechanism_of_action"),
                "action_type": mech.get("action_type"),
                "target_chembl_id": mech.get("target_chembl_id"),
                "target_name": mech.get("target_pref_name"),
            })
    
    df = pd.DataFrame(results)
    
    console.print(f"[green]Retrieved {len(df)} mechanism records for {len(chembl_ids)} molecules[/green]")
    
    return df


def query_chembl_drug_indications(
    chembl_id_mapping: pd.DataFrame,
    config: Dict[str, Any]
) -> pd.DataFrame:
    """
    Query ChEMBL for approved drug indications.
    
    Args:
        chembl_id_mapping: DataFrame with drug_id and chembl_id columns
        config: Configuration dictionary
        
    Returns:
        DataFrame with indication data
    """
    console.print("[blue]Querying ChEMBL for drug indications...[/blue]")
    
    chembl_config = ChEMBLConfig(**config)
    chembl_client = ChEMBLClient(chembl_config)
    
    # Get unique ChEMBL IDs
    chembl_ids = chembl_id_mapping[chembl_id_mapping["chembl_id"].notna()]["chembl_id"].unique()
    
    results = []
    
    for chembl_id in track(chembl_ids, description="Fetching indications..."):
        indications = chembl_client.get_drug_indications(chembl_id)
        
        for indication in indications:
            results.append({
                "molecule_chembl_id": chembl_id,
                "indication": indication.get("indication"),
                "max_phase_for_ind": indication.get("max_phase_for_ind"),
                "mesh_id": indication.get("mesh_id"),
                "mesh_heading": indication.get("mesh_heading"),
                "efo_id": indication.get("efo_id"),
                "efo_term": indication.get("efo_term"),
            })
    
    df = pd.DataFrame(results)
    
    console.print(f"[green]Retrieved {len(df)} indication records for {len(chembl_ids)} molecules[/green]")
    
    return df


def query_chembl_bioactivities(
    chembl_id_mapping: pd.DataFrame,
    config: Dict[str, Any]
) -> pd.DataFrame:
    """
    Query ChEMBL for bioactivity data (IC50, Ki, EC50, etc.).
    
    Args:
        chembl_id_mapping: DataFrame with drug_id and chembl_id columns
        config: Configuration dictionary
        
    Returns:
        DataFrame with bioactivity data
    """
    console.print("[blue]Querying ChEMBL for bioactivity data...[/blue]")
    
    chembl_config = ChEMBLConfig(**config)
    chembl_client = ChEMBLClient(chembl_config)
    
    # Get unique ChEMBL IDs
    chembl_ids = chembl_id_mapping[chembl_id_mapping["chembl_id"].notna()]["chembl_id"].unique()
    
    # Apply limit if configured
    if chembl_config.max_drugs_to_process:
        chembl_ids = chembl_ids[:chembl_config.max_drugs_to_process]
        console.print(f"[yellow]Limiting to first {chembl_config.max_drugs_to_process} molecules for testing[/yellow]")
    
    results = []
    
    for chembl_id in track(chembl_ids, description="Fetching bioactivities..."):
        activities = chembl_client.get_bioactivities(chembl_id)
        
        for activity in activities:
            results.append({
                "molecule_chembl_id": chembl_id,
                "target_chembl_id": activity.get("target_chembl_id"),
                "target_pref_name": activity.get("target_pref_name"),
                "target_organism": activity.get("target_organism"),
                "standard_type": activity.get("standard_type"),
                "standard_value": activity.get("standard_value"),
                "standard_units": activity.get("standard_units"),
                "pchembl_value": activity.get("pchembl_value"),
                "assay_type": activity.get("assay_type"),
                "assay_description": activity.get("assay_description"),
                "activity_comment": activity.get("activity_comment"),
            })
    
    df = pd.DataFrame(results)
    
    console.print(f"[green]Retrieved {len(df)} bioactivity records for {len(chembl_ids)} molecules[/green]")
    
    return df


def extract_unique_target_ids(
    bioactivities_df: pd.DataFrame,
    mechanisms_df: pd.DataFrame
) -> List[str]:
    """
    Extract unique ChEMBL target IDs from bioactivity and mechanism data.
    
    Args:
        bioactivities_df: DataFrame with bioactivity data
        mechanisms_df: DataFrame with mechanism data
        
    Returns:
        List of unique ChEMBL target IDs
    """
    console.print("[blue]Extracting unique target IDs...[/blue]")
    
    target_ids = set()
    
    # From bioactivities
    if not bioactivities_df.empty and "target_chembl_id" in bioactivities_df.columns:
        target_ids.update(bioactivities_df["target_chembl_id"].dropna().unique())
    
    # From mechanisms
    if not mechanisms_df.empty and "target_chembl_id" in mechanisms_df.columns:
        target_ids.update(mechanisms_df["target_chembl_id"].dropna().unique())
    
    target_ids = sorted(list(target_ids))
    
    console.print(f"[green]Found {len(target_ids)} unique target IDs[/green]")
    
    return target_ids


def query_chembl_targets(
    target_ids: List[str],
    config: Dict[str, Any]
) -> pd.DataFrame:
    """
    Query ChEMBL for target information.
    
    Args:
        target_ids: List of ChEMBL target IDs
        config: Configuration dictionary
        
    Returns:
        DataFrame with target data
    """
    console.print("[blue]Querying ChEMBL for target information...[/blue]")
    
    chembl_config = ChEMBLConfig(**config)
    chembl_client = ChEMBLClient(chembl_config)
    
    results = []
    
    for target_id in track(target_ids, description="Fetching targets..."):
        target_data = chembl_client.get_target(target_id)
        
        if target_data:
            results.append({
                "chembl_id": target_id,
                "pref_name": target_data.get("pref_name"),
                "target_type": target_data.get("target_type"),
                "organism": target_data.get("organism"),
            })
    
    df = pd.DataFrame(results)
    
    console.print(f"[green]Retrieved data for {len(df)} targets[/green]")
    
    return df


def link_bioactivities_to_drugs(
    bioactivities_df: pd.DataFrame,
    chembl_id_mapping: pd.DataFrame,
    db_manager
) -> pd.DataFrame:
    """
    Link bioactivities to drugs via ChEMBL ID mapping.
    
    Args:
        bioactivities_df: DataFrame with bioactivity data
        chembl_id_mapping: DataFrame with drug_id to chembl_id mapping
        db_manager: DatabaseManager instance (for looking up target IDs)
        
    Returns:
        DataFrame with drug_id column added
    """
    console.print("[blue]Linking bioactivities to drugs...[/blue]")
    
    # Merge with mapping to get drug_id
    linked = bioactivities_df.merge(
        chembl_id_mapping[["drug_id", "chembl_id"]],
        left_on="molecule_chembl_id",
        right_on="chembl_id",
        how="left"
    )
    
    # Filter to records that successfully linked
    linked = linked[linked["drug_id"].notna()].copy()
    
    # Add source field
    linked["source"] = "chembl"
    
    console.print(f"[green]Linked {len(linked)} bioactivity records to drugs[/green]")
    
    return linked


def link_mechanisms_to_drugs(
    mechanisms_df: pd.DataFrame,
    chembl_id_mapping: pd.DataFrame
) -> pd.DataFrame:
    """
    Link mechanisms to drugs via ChEMBL ID mapping.
    
    Args:
        mechanisms_df: DataFrame with mechanism data
        chembl_id_mapping: DataFrame with drug_id to chembl_id mapping
        
    Returns:
        DataFrame with drug_id column added and formatted for database insertion
    """
    console.print("[blue]Linking mechanisms to drugs...[/blue]")
    
    # Merge with mapping to get drug_id
    linked = mechanisms_df.merge(
        chembl_id_mapping[["drug_id", "chembl_id"]],
        left_on="molecule_chembl_id",
        right_on="chembl_id",
        how="left"
    )
    
    # Filter to records that successfully linked
    linked = linked[linked["drug_id"].notna()].copy()
    
    # Format for database insertion
    linked = linked.rename(columns={
        "mechanism_of_action": "description",
        "target_name": "target"
    })
    
    # Add source field
    linked["source"] = "chembl"
    
    console.print(f"[green]Linked {len(linked)} mechanism records to drugs[/green]")
    
    return linked


def link_indications_to_drugs(
    indications_df: pd.DataFrame,
    chembl_id_mapping: pd.DataFrame
) -> pd.DataFrame:
    """
    Link indications to drugs via ChEMBL ID mapping.
    
    Args:
        indications_df: DataFrame with indication data
        chembl_id_mapping: DataFrame with drug_id to chembl_id mapping
        
    Returns:
        DataFrame with drug_id column added and formatted for database insertion
    """
    console.print("[blue]Linking indications to drugs...[/blue]")
    
    # Merge with mapping to get drug_id
    linked = indications_df.merge(
        chembl_id_mapping[["drug_id", "chembl_id"]],
        left_on="molecule_chembl_id",
        right_on="chembl_id",
        how="left"
    )
    
    # Filter to records that successfully linked
    linked = linked[linked["drug_id"].notna()].copy()
    
    # Format for database insertion
    linked = linked.rename(columns={
        "indication": "description",
        "mesh_heading": "condition",
        "efo_term": "therapeutic_area"
    })
    
    # Set indication_type based on max_phase
    linked["indication_type"] = "chembl_approved"
    
    # Add source field
    linked["source"] = "chembl"
    
    console.print(f"[green]Linked {len(linked)} indication records to drugs[/green]")
    
    return linked

