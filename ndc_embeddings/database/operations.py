"""Database operations and custom Kedro datasets."""

from pathlib import Path
from typing import Any, Dict, Optional

from sqlalchemy import create_engine, Engine
from sqlalchemy.orm import Session, sessionmaker
from kedro.io import AbstractDataset

from ndc_embeddings.database.schema import Base, Drug, ActiveCompound, MechanismOfAction, Indication, Contraindication, Reference, NDCRecord, ChEMBLTarget, Bioactivity


class DatabaseManager:
    """Manages database connections and operations."""
    
    def __init__(self, database_url: str, echo: bool = False):
        """
        Initialize database manager.
        
        Args:
            database_url: SQLAlchemy database URL (e.g., 'sqlite:///data.db')
            echo: Whether to log SQL queries
        """
        self.engine = create_engine(database_url, echo=echo)
        self.SessionLocal = sessionmaker(bind=self.engine)
    
    def create_tables(self):
        """Create all tables in the database."""
        Base.metadata.create_all(self.engine)
    
    def drop_tables(self):
        """Drop all tables in the database."""
        Base.metadata.drop_all(self.engine)
    
    def get_session(self) -> Session:
        """Get a new database session."""
        return self.SessionLocal()
    
    def close(self):
        """Close the database connection."""
        self.engine.dispose()


class SQLiteDataset(AbstractDataset):
    """Custom Kedro dataset for SQLite database operations."""
    
    def __init__(self, filepath: str, echo: bool = False):
        """
        Initialize SQLite dataset.
        
        Args:
            filepath: Path to SQLite database file
            echo: Whether to log SQL queries
        """
        self._filepath = Path(filepath)
        self._echo = echo
        self._database_url = f"sqlite:///{self._filepath}"
        self._db_manager: Optional[DatabaseManager] = None
    
    @property
    def db_manager(self) -> DatabaseManager:
        """Lazy initialization of database manager."""
        if self._db_manager is None:
            self._db_manager = DatabaseManager(self._database_url, self._echo)
            # Create tables if they don't exist
            self._db_manager.create_tables()
        return self._db_manager
    
    def _load(self) -> DatabaseManager:
        """
        Load the database manager.
        
        Returns:
            DatabaseManager instance
        """
        return self.db_manager
    
    def _save(self, data: Any) -> None:
        """
        This dataset doesn't support direct saving.
        Use the database manager's session to save data.
        
        Args:
            data: Not used
        """
        # This is a pass-through dataset
        # Actual saving happens through session operations in nodes
        pass
    
    def _describe(self) -> Dict[str, Any]:
        """
        Describe the dataset.
        
        Returns:
            Dataset description
        """
        return {
            "filepath": str(self._filepath),
            "database_url": self._database_url,
            "echo": self._echo,
        }
    
    def _exists(self) -> bool:
        """
        Check if the database file exists.
        
        Returns:
            True if file exists
        """
        return self._filepath.exists()


def bulk_insert_drugs(session: Session, drug_records: list[Dict[str, Any]]) -> int:
    """
    Bulk insert drug records into the database.
    
    Args:
        session: SQLAlchemy session
        drug_records: List of drug record dictionaries
        
    Returns:
        Number of records inserted
    """
    count = 0
    for record in drug_records:
        # Check if drug already exists
        existing = session.query(Drug).filter_by(ndc_code=record.get("ndc_code")).first()
        if existing:
            continue
        
        # Create drug record
        drug = Drug(
            ndc_code=record.get("ndc_code"),
            product_ndc=record.get("product_ndc"),
            brand_name=record.get("brand_name"),
            generic_name=record.get("generic_name"),
            product_type=record.get("product_type"),
            route=record.get("route"),
            dosage_form=record.get("dosage_form"),
            labeler_name=record.get("labeler_name"),
            marketing_category=record.get("marketing_category"),
            marketing_start_date=record.get("marketing_start_date"),
            marketing_end_date=record.get("marketing_end_date"),
        )
        
        session.add(drug)
        count += 1
    
    session.commit()
    return count


def upsert_drug_with_related_data(
    session: Session,
    drug_data: Dict[str, Any],
    active_compounds: Optional[list[Dict[str, Any]]] = None,
    mechanisms: Optional[list[Dict[str, Any]]] = None,
    indications: Optional[list[Dict[str, Any]]] = None,
    contraindications: Optional[list[Dict[str, Any]]] = None,
    references: Optional[list[Dict[str, Any]]] = None,
    ndc_record_data: Optional[Dict[str, Any]] = None,
) -> Drug:
    """
    Insert or update a drug with all related data.
    
    Args:
        session: SQLAlchemy session
        drug_data: Dictionary with drug information
        active_compounds: List of active compound dictionaries
        mechanisms: List of mechanism of action dictionaries
        indications: List of indication dictionaries
        contraindications: List of contraindication dictionaries
        references: List of reference dictionaries
        ndc_record_data: Raw NDC record data
        
    Returns:
        Drug instance
    """
    # Get or create drug
    drug = session.query(Drug).filter_by(ndc_code=drug_data["ndc_code"]).first()
    
    if drug:
        # Update existing drug
        for key, value in drug_data.items():
            if key != "ndc_code" and hasattr(drug, key):
                setattr(drug, key, value)
    else:
        # Create new drug
        drug = Drug(**drug_data)
        session.add(drug)
        session.flush()  # Ensure drug.id is available
    
    # Add active compounds
    if active_compounds:
        for compound_data in active_compounds:
            compound = ActiveCompound(drug_id=drug.id, **compound_data)
            session.add(compound)
    
    # Add mechanisms
    if mechanisms:
        for mechanism_data in mechanisms:
            mechanism = MechanismOfAction(drug_id=drug.id, **mechanism_data)
            session.add(mechanism)
    
    # Add indications
    if indications:
        for indication_data in indications:
            indication = Indication(drug_id=drug.id, **indication_data)
            session.add(indication)
    
    # Add contraindications
    if contraindications:
        for contraindication_data in contraindications:
            contraindication = Contraindication(drug_id=drug.id, **contraindication_data)
            session.add(contraindication)
    
    # Add references
    if references:
        for reference_data in references:
            reference = Reference(drug_id=drug.id, **reference_data)
            session.add(reference)
    
    # Add/update NDC record
    if ndc_record_data:
        ndc_record = session.query(NDCRecord).filter_by(drug_id=drug.id).first()
        if ndc_record:
            ndc_record.raw_data = ndc_record_data
        else:
            ndc_record = NDCRecord(drug_id=drug.id, raw_data=ndc_record_data)
            session.add(ndc_record)
    
    session.commit()
    session.refresh(drug)
    
    return drug


def get_drug_by_ndc(session: Session, ndc_code: str) -> Optional[Drug]:
    """
    Get a drug by NDC code.
    
    Args:
        session: SQLAlchemy session
        ndc_code: NDC code
        
    Returns:
        Drug instance or None
    """
    return session.query(Drug).filter_by(ndc_code=ndc_code).first()


def get_all_drugs(session: Session, limit: Optional[int] = None) -> list[Drug]:
    """
    Get all drugs from the database.
    
    Args:
        session: SQLAlchemy session
        limit: Maximum number of records to return
        
    Returns:
        List of Drug instances
    """
    query = session.query(Drug)
    if limit:
        query = query.limit(limit)
    return query.all()


def get_unique_active_ingredients(session: Session) -> list[str]:
    """
    Get unique active ingredient names from all NDC records.
    
    This queries the raw NDC data and extracts unique active ingredient names
    from the active_ingredients field.
    
    Args:
        session: SQLAlchemy session
        
    Returns:
        List of unique ingredient names
    """
    from sqlalchemy import func
    import json
    
    # Query all NDC records
    ndc_records = session.query(NDCRecord).all()
    
    ingredient_names = set()
    
    for record in ndc_records:
        raw_data = record.raw_data
        active_ingredients = raw_data.get("active_ingredients", [])
        
        for ingredient in active_ingredients:
            name = ingredient.get("name", "").strip()
            if name:
                ingredient_names.add(name)
    
    return sorted(list(ingredient_names))


def bulk_upsert_active_compounds(
    session: Session,
    compounds: list[Dict[str, Any]]
) -> int:
    """
    Bulk insert or update active compounds in the database.
    
    Links compounds to drugs by matching ingredient names.
    
    Args:
        session: SQLAlchemy session
        compounds: List of compound dictionaries with keys:
            - ingredient_name: Name to match with drugs
            - smiles: SMILES string
            - inchi_key: InChI Key
            - pubchem_cid: PubChem CID
            - molecular_formula: Molecular formula
            - molecular_weight: Molecular weight
            
    Returns:
        Number of compounds inserted/updated
    """
    count = 0
    
    for compound_data in compounds:
        ingredient_name = compound_data.get("ingredient_name")
        if not ingredient_name:
            continue
        
        # Find all drugs that have this ingredient in their raw NDC data
        ndc_records = session.query(NDCRecord).all()
        
        matching_drug_ids = []
        for record in ndc_records:
            raw_data = record.raw_data
            active_ingredients = raw_data.get("active_ingredients", [])
            
            for ingredient in active_ingredients:
                if ingredient.get("name", "").strip() == ingredient_name:
                    matching_drug_ids.append(record.drug_id)
                    break
        
        # Create or update compound for each matching drug
        for drug_id in matching_drug_ids:
            # Check if compound already exists for this drug and ingredient
            existing = session.query(ActiveCompound).filter_by(
                drug_id=drug_id,
                name=ingredient_name
            ).first()
            
            if existing:
                # Update existing compound
                existing.smiles = compound_data.get("smiles")
                existing.inchi_key = compound_data.get("inchi_key")
                existing.pubchem_cid = str(compound_data.get("pubchem_cid")) if compound_data.get("pubchem_cid") else None
                existing.source = "pubchem"
            else:
                # Get strength from raw data if available
                strength = None
                ndc_record = session.query(NDCRecord).filter_by(drug_id=drug_id).first()
                if ndc_record:
                    active_ingredients = ndc_record.raw_data.get("active_ingredients", [])
                    for ingredient in active_ingredients:
                        if ingredient.get("name", "").strip() == ingredient_name:
                            strength = ingredient.get("strength")
                            break
                
                # Create new compound
                compound = ActiveCompound(
                    drug_id=drug_id,
                    name=ingredient_name,
                    strength=strength,
                    smiles=compound_data.get("smiles"),
                    inchi_key=compound_data.get("inchi_key"),
                    pubchem_cid=str(compound_data.get("pubchem_cid")) if compound_data.get("pubchem_cid") else None,
                    source="pubchem",
                )
                session.add(compound)
            
            count += 1
    
    session.commit()
    return count


def get_drugs_with_ndc_codes(session: Session) -> Dict[str, int]:
    """
    Get all drugs with their NDC codes for matching.
    
    Returns a dictionary mapping NDC codes to drug IDs.
    
    Args:
        session: SQLAlchemy session
        
    Returns:
        Dictionary mapping NDC code to drug ID
    """
    drugs = session.query(Drug).filter(Drug.ndc_code.isnot(None)).all()
    
    ndc_to_drug_id = {}
    for drug in drugs:
        ndc_to_drug_id[drug.ndc_code] = drug.id
    
    return ndc_to_drug_id


def bulk_upsert_indications(
    session: Session,
    indications: list[Dict[str, Any]]
) -> int:
    """
    Bulk insert or update indications in the database.
    
    Args:
        session: SQLAlchemy session
        indications: List of indication dictionaries with keys:
            - drug_id: Drug ID
            - description: Indication description
            - indication_type: Type (primary, warning, adverse_reaction, etc.)
            - condition: Medical condition (optional)
            - therapeutic_area: Therapeutic area (optional)
            - source: Data source (e.g., "dailymed")
            
    Returns:
        Number of indications inserted/updated
    """
    count = 0
    
    for indication_data in indications:
        drug_id = indication_data.get("drug_id")
        if not drug_id:
            continue
        
        description = indication_data.get("description", "")
        indication_type = indication_data.get("indication_type", "primary")
        source = indication_data.get("source", "unknown")
        
        # Check if indication already exists for this drug and type
        existing = session.query(Indication).filter_by(
            drug_id=drug_id,
            indication_type=indication_type,
            source=source
        ).first()
        
        if existing:
            # Update existing indication
            existing.description = description
            if "condition" in indication_data:
                existing.condition = indication_data["condition"]
            if "therapeutic_area" in indication_data:
                existing.therapeutic_area = indication_data["therapeutic_area"]
        else:
            # Create new indication
            indication = Indication(
                drug_id=drug_id,
                description=description,
                condition=indication_data.get("condition"),
                therapeutic_area=indication_data.get("therapeutic_area"),
                indication_type=indication_type,
                source=source,
            )
            session.add(indication)
        
        count += 1
    
    session.commit()
    return count


def bulk_upsert_contraindications(
    session: Session,
    contraindications: list[Dict[str, Any]]
) -> int:
    """
    Bulk insert or update contraindications in the database.
    
    Args:
        session: SQLAlchemy session
        contraindications: List of contraindication dictionaries with keys:
            - drug_id: Drug ID
            - description: Contraindication description
            - severity: Severity level (absolute, relative, precaution)
            - condition: Related medical condition (optional)
            - source: Data source (e.g., "dailymed")
            
    Returns:
        Number of contraindications inserted/updated
    """
    count = 0
    
    for contraindication_data in contraindications:
        drug_id = contraindication_data.get("drug_id")
        if not drug_id:
            continue
        
        description = contraindication_data.get("description", "")
        severity = contraindication_data.get("severity", "absolute")
        source = contraindication_data.get("source", "unknown")
        
        # Check if contraindication already exists for this drug
        existing = session.query(Contraindication).filter_by(
            drug_id=drug_id,
            severity=severity,
            source=source
        ).first()
        
        if existing:
            # Update existing contraindication
            existing.description = description
            if "condition" in contraindication_data:
                existing.condition = contraindication_data["condition"]
        else:
            # Create new contraindication
            contraindication = Contraindication(
                drug_id=drug_id,
                description=description,
                severity=severity,
                condition=contraindication_data.get("condition"),
                source=source,
            )
            session.add(contraindication)
        
        count += 1
    
    session.commit()
    return count


def bulk_upsert_chembl_targets(
    session: Session,
    targets: list[Dict[str, Any]]
) -> int:
    """
    Bulk insert or update ChEMBL targets in the database.
    
    Args:
        session: SQLAlchemy session
        targets: List of target dictionaries with keys:
            - chembl_id: ChEMBL target ID (unique identifier)
            - pref_name: Preferred target name
            - target_type: Type (SINGLE PROTEIN, PROTEIN COMPLEX, etc.)
            - organism: Organism name
            
    Returns:
        Number of targets inserted/updated
    """
    count = 0
    
    for target_data in targets:
        chembl_id = target_data.get("chembl_id")
        if not chembl_id:
            continue
        
        # Check if target already exists
        existing = session.query(ChEMBLTarget).filter_by(chembl_id=chembl_id).first()
        
        if existing:
            # Update existing target
            if "pref_name" in target_data:
                existing.pref_name = target_data["pref_name"]
            if "target_type" in target_data:
                existing.target_type = target_data["target_type"]
            if "organism" in target_data:
                existing.organism = target_data["organism"]
        else:
            # Create new target
            target = ChEMBLTarget(
                chembl_id=chembl_id,
                pref_name=target_data.get("pref_name"),
                target_type=target_data.get("target_type"),
                organism=target_data.get("organism"),
            )
            session.add(target)
        
        count += 1
    
    session.commit()
    return count


def bulk_insert_bioactivities(
    session: Session,
    bioactivities: list[Dict[str, Any]]
) -> int:
    """
    Bulk insert bioactivities in the database.
    
    Args:
        session: SQLAlchemy session
        bioactivities: List of bioactivity dictionaries with keys:
            - drug_id: Drug ID (required)
            - target_chembl_id: ChEMBL target ID
            - molecule_chembl_id: ChEMBL molecule ID
            - standard_type: Activity type (IC50, Ki, EC50, Kd, etc.)
            - standard_value: Numeric value
            - standard_units: Units (nM, uM, etc.)
            - pchembl_value: -log10 molar activity
            - assay_type: Assay type (Binding, Functional, etc.)
            - assay_description: Description of the assay
            - activity_comment: Additional comments
            - source: Data source (e.g., "chembl")
            
    Returns:
        Number of bioactivities inserted
    """
    count = 0
    
    for bioactivity_data in bioactivities:
        drug_id = bioactivity_data.get("drug_id")
        if not drug_id:
            continue
        
        # Resolve target_id from target_chembl_id if provided
        target_id = None
        target_chembl_id = bioactivity_data.get("target_chembl_id")
        if target_chembl_id:
            target = session.query(ChEMBLTarget).filter_by(chembl_id=target_chembl_id).first()
            if target:
                target_id = target.id
        
        # Create new bioactivity
        bioactivity = Bioactivity(
            drug_id=drug_id,
            target_id=target_id,
            molecule_chembl_id=bioactivity_data.get("molecule_chembl_id"),
            target_chembl_id=target_chembl_id,
            standard_type=bioactivity_data.get("standard_type"),
            standard_value=bioactivity_data.get("standard_value"),
            standard_units=bioactivity_data.get("standard_units"),
            pchembl_value=bioactivity_data.get("pchembl_value"),
            assay_type=bioactivity_data.get("assay_type"),
            assay_description=bioactivity_data.get("assay_description"),
            activity_comment=bioactivity_data.get("activity_comment"),
            source=bioactivity_data.get("source", "chembl"),
        )
        session.add(bioactivity)
        count += 1
    
    session.commit()
    return count


def bulk_upsert_mechanisms_from_chembl(
    session: Session,
    mechanisms: list[Dict[str, Any]]
) -> int:
    """
    Bulk insert or update mechanisms of action from ChEMBL in the database.
    
    Args:
        session: SQLAlchemy session
        mechanisms: List of mechanism dictionaries with keys:
            - drug_id: Drug ID (required)
            - description: Mechanism description / action type
            - target: Target name
            - pathway: Biological pathway (optional)
            - source: Data source (should be "chembl")
            
    Returns:
        Number of mechanisms inserted/updated
    """
    count = 0
    
    for mechanism_data in mechanisms:
        drug_id = mechanism_data.get("drug_id")
        if not drug_id:
            continue
        
        description = mechanism_data.get("description", "")
        target = mechanism_data.get("target")
        source = mechanism_data.get("source", "chembl")
        
        # Check if mechanism already exists for this drug, target, and source
        existing = session.query(MechanismOfAction).filter_by(
            drug_id=drug_id,
            target=target,
            source=source
        ).first()
        
        if existing:
            # Update existing mechanism
            existing.description = description
            if "pathway" in mechanism_data:
                existing.pathway = mechanism_data["pathway"]
        else:
            # Create new mechanism
            mechanism = MechanismOfAction(
                drug_id=drug_id,
                description=description,
                target=target,
                pathway=mechanism_data.get("pathway"),
                source=source,
            )
            session.add(mechanism)
        
        count += 1
    
    session.commit()
    return count


def update_compound_chembl_ids(
    session: Session,
    mapping: Dict[int, str]
) -> int:
    """
    Update ChEMBL IDs for active compounds.
    
    Args:
        session: SQLAlchemy session
        mapping: Dictionary mapping compound ID to ChEMBL ID
        
    Returns:
        Number of compounds updated
    """
    count = 0
    
    for compound_id, chembl_id in mapping.items():
        compound = session.query(ActiveCompound).filter_by(id=compound_id).first()
        if compound:
            compound.chembl_id = chembl_id
            count += 1
    
    session.commit()
    return count


def get_drugs_with_active_compounds(session: Session, limit: Optional[int] = None):
    """
    Get all drugs with their active compounds for ChEMBL mapping.
    
    Args:
        session: SQLAlchemy session
        limit: Maximum number of drugs to return
        
    Returns:
        List of Drug instances with active_compounds relationship loaded
    """
    from sqlalchemy.orm import joinedload
    
    query = session.query(Drug).options(
        joinedload(Drug.active_compounds)
    ).filter(
        Drug.active_compounds.any()
    )
    
    if limit:
        query = query.limit(limit)
    
    return query.all()

