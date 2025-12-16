"""SQLAlchemy database schema for drug information."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    JSON,
    Index,
    Float,
)
from sqlalchemy.orm import DeclarativeBase, relationship, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all database models."""
    pass


class Drug(Base):
    """Main drug table containing core drug information."""
    
    __tablename__ = "drugs"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ndc_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    product_ndc: Mapped[Optional[str]] = mapped_column(String(20), index=True)
    
    # Basic drug information
    brand_name: Mapped[Optional[str]] = mapped_column(String(500))
    generic_name: Mapped[Optional[str]] = mapped_column(String(500))
    product_type: Mapped[Optional[str]] = mapped_column(String(100))
    route: Mapped[Optional[str]] = mapped_column(String(200))
    dosage_form: Mapped[Optional[str]] = mapped_column(String(200))
    
    # Manufacturer information
    labeler_name: Mapped[Optional[str]] = mapped_column(String(500))
    
    # Marketing status
    marketing_category: Mapped[Optional[str]] = mapped_column(String(100))
    marketing_start_date: Mapped[Optional[str]] = mapped_column(String(20))
    marketing_end_date: Mapped[Optional[str]] = mapped_column(String(20))
    
    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    active_compounds: Mapped[list["ActiveCompound"]] = relationship(
        "ActiveCompound", back_populates="drug", cascade="all, delete-orphan"
    )
    mechanisms: Mapped[list["MechanismOfAction"]] = relationship(
        "MechanismOfAction", back_populates="drug", cascade="all, delete-orphan"
    )
    indications: Mapped[list["Indication"]] = relationship(
        "Indication", back_populates="drug", cascade="all, delete-orphan"
    )
    contraindications: Mapped[list["Contraindication"]] = relationship(
        "Contraindication", back_populates="drug", cascade="all, delete-orphan"
    )
    references: Mapped[list["Reference"]] = relationship(
        "Reference", back_populates="drug", cascade="all, delete-orphan"
    )
    ndc_record: Mapped[Optional["NDCRecord"]] = relationship(
        "NDCRecord", back_populates="drug", uselist=False, cascade="all, delete-orphan"
    )
    bioactivities: Mapped[list["Bioactivity"]] = relationship(
        "Bioactivity", back_populates="drug", cascade="all, delete-orphan"
    )
    
    def __repr__(self) -> str:
        return f"<Drug(ndc_code='{self.ndc_code}', brand_name='{self.brand_name}')>"


class ActiveCompound(Base):
    """Active pharmaceutical ingredients with chemical structures."""
    
    __tablename__ = "active_compounds"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drug_id: Mapped[int] = mapped_column(Integer, ForeignKey("drugs.id"), nullable=False, index=True)
    
    # Compound information
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    strength: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Chemical structure information
    smiles: Mapped[Optional[str]] = mapped_column(Text)  # SMILES notation
    inchi_key: Mapped[Optional[str]] = mapped_column(String(27), index=True)  # InChI Key
    cas_number: Mapped[Optional[str]] = mapped_column(String(50))
    
    # External identifiers
    pubchem_cid: Mapped[Optional[str]] = mapped_column(String(50))
    chembl_id: Mapped[Optional[str]] = mapped_column(String(50))
    
    # Metadata
    source: Mapped[Optional[str]] = mapped_column(String(100))  # Data source
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    drug: Mapped["Drug"] = relationship("Drug", back_populates="active_compounds")
    
    def __repr__(self) -> str:
        return f"<ActiveCompound(name='{self.name}', smiles='{self.smiles}')>"


class MechanismOfAction(Base):
    """Mechanism of action descriptions for drugs."""
    
    __tablename__ = "mechanisms_of_action"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drug_id: Mapped[int] = mapped_column(Integer, ForeignKey("drugs.id"), nullable=False, index=True)
    
    # Mechanism information
    description: Mapped[str] = mapped_column(Text, nullable=False)
    target: Mapped[Optional[str]] = mapped_column(String(500))  # Molecular target
    pathway: Mapped[Optional[str]] = mapped_column(String(500))  # Biological pathway
    
    # Source and confidence
    source: Mapped[Optional[str]] = mapped_column(String(100))
    confidence_score: Mapped[Optional[str]] = mapped_column(String(50))
    
    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    drug: Mapped["Drug"] = relationship("Drug", back_populates="mechanisms")
    
    def __repr__(self) -> str:
        return f"<MechanismOfAction(drug_id={self.drug_id}, target='{self.target}')>"


class Indication(Base):
    """Drug indications - what the drug does and where it's used."""
    
    __tablename__ = "indications"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drug_id: Mapped[int] = mapped_column(Integer, ForeignKey("drugs.id"), nullable=False, index=True)
    
    # Indication information
    description: Mapped[str] = mapped_column(Text, nullable=False)
    condition: Mapped[Optional[str]] = mapped_column(String(500))  # Medical condition
    therapeutic_area: Mapped[Optional[str]] = mapped_column(String(200))
    
    # Approval and status
    approval_status: Mapped[Optional[str]] = mapped_column(String(50))
    indication_type: Mapped[Optional[str]] = mapped_column(String(50))  # primary, secondary, off-label
    
    # Source
    source: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    drug: Mapped["Drug"] = relationship("Drug", back_populates="indications")
    
    def __repr__(self) -> str:
        return f"<Indication(drug_id={self.drug_id}, condition='{self.condition}')>"


class Contraindication(Base):
    """Drug contraindications."""
    
    __tablename__ = "contraindications"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drug_id: Mapped[int] = mapped_column(Integer, ForeignKey("drugs.id"), nullable=False, index=True)
    
    # Contraindication information
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[Optional[str]] = mapped_column(String(50))  # absolute, relative, precaution
    condition: Mapped[Optional[str]] = mapped_column(String(500))
    
    # Source
    source: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    drug: Mapped["Drug"] = relationship("Drug", back_populates="contraindications")
    
    def __repr__(self) -> str:
        return f"<Contraindication(drug_id={self.drug_id}, severity='{self.severity}')>"


class Reference(Base):
    """Literature references and clinical trial links."""
    
    __tablename__ = "references"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drug_id: Mapped[int] = mapped_column(Integer, ForeignKey("drugs.id"), nullable=False, index=True)
    
    # Reference information
    title: Mapped[Optional[str]] = mapped_column(String(1000))
    authors: Mapped[Optional[str]] = mapped_column(Text)
    journal: Mapped[Optional[str]] = mapped_column(String(500))
    publication_date: Mapped[Optional[str]] = mapped_column(String(50))
    
    # Identifiers
    pmid: Mapped[Optional[str]] = mapped_column(String(20), index=True)  # PubMed ID
    doi: Mapped[Optional[str]] = mapped_column(String(100))
    clinical_trial_id: Mapped[Optional[str]] = mapped_column(String(50), index=True)  # ClinicalTrials.gov ID
    
    # URLs
    url: Mapped[Optional[str]] = mapped_column(String(1000))
    
    # Reference type
    reference_type: Mapped[Optional[str]] = mapped_column(String(50))  # clinical_trial, research_paper, review
    
    # Source
    source: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    drug: Mapped["Drug"] = relationship("Drug", back_populates="references")
    
    def __repr__(self) -> str:
        return f"<Reference(drug_id={self.drug_id}, pmid='{self.pmid}', title='{self.title}')>"


class NDCRecord(Base):
    """Raw NDC record data from FDA."""
    
    __tablename__ = "ndc_records"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drug_id: Mapped[int] = mapped_column(Integer, ForeignKey("drugs.id"), nullable=False, unique=True, index=True)
    
    # Raw JSON data
    raw_data: Mapped[dict] = mapped_column(JSON, nullable=False)
    
    # Metadata
    ingested_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    drug: Mapped["Drug"] = relationship("Drug", back_populates="ndc_record")
    
    def __repr__(self) -> str:
        return f"<NDCRecord(drug_id={self.drug_id})>"


class ChEMBLTarget(Base):
    """Gene/protein targets from ChEMBL database."""
    
    __tablename__ = "chembl_targets"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chembl_id: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    
    # Target information
    pref_name: Mapped[Optional[str]] = mapped_column(String(500))  # Preferred name
    target_type: Mapped[Optional[str]] = mapped_column(String(100))  # SINGLE PROTEIN, PROTEIN COMPLEX, etc.
    organism: Mapped[Optional[str]] = mapped_column(String(200))  # Organism name
    
    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    bioactivities: Mapped[list["Bioactivity"]] = relationship(
        "Bioactivity", back_populates="target", cascade="all, delete-orphan"
    )
    
    def __repr__(self) -> str:
        return f"<ChEMBLTarget(chembl_id='{self.chembl_id}', pref_name='{self.pref_name}')>"


class Bioactivity(Base):
    """Bioactivity measurements from ChEMBL (IC50, Ki, EC50, etc.)."""
    
    __tablename__ = "bioactivities"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drug_id: Mapped[int] = mapped_column(Integer, ForeignKey("drugs.id"), nullable=False, index=True)
    target_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("chembl_targets.id"), index=True)
    
    # ChEMBL identifiers
    molecule_chembl_id: Mapped[Optional[str]] = mapped_column(String(20), index=True)
    target_chembl_id: Mapped[Optional[str]] = mapped_column(String(20))
    
    # Activity measurement
    standard_type: Mapped[Optional[str]] = mapped_column(String(50), index=True)  # IC50, Ki, EC50, Kd, etc.
    standard_value: Mapped[Optional[float]] = mapped_column(Float)  # Numeric value
    standard_units: Mapped[Optional[str]] = mapped_column(String(50))  # nM, uM, etc.
    pchembl_value: Mapped[Optional[float]] = mapped_column(Float)  # -log10 molar activity
    
    # Assay details
    assay_type: Mapped[Optional[str]] = mapped_column(String(100))  # Binding, Functional, etc.
    assay_description: Mapped[Optional[str]] = mapped_column(Text)
    activity_comment: Mapped[Optional[str]] = mapped_column(Text)
    
    # Source
    source: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    drug: Mapped["Drug"] = relationship("Drug", back_populates="bioactivities")
    target: Mapped[Optional["ChEMBLTarget"]] = relationship("ChEMBLTarget", back_populates="bioactivities")
    
    def __repr__(self) -> str:
        return f"<Bioactivity(drug_id={self.drug_id}, standard_type='{self.standard_type}', value={self.standard_value})>"


# Create indexes for better query performance
Index("idx_drug_brand_name", Drug.brand_name)
Index("idx_drug_generic_name", Drug.generic_name)
Index("idx_compound_name", ActiveCompound.name)
Index("idx_compound_chembl_id", ActiveCompound.chembl_id)
Index("idx_indication_condition", Indication.condition)
Index("idx_bioactivity_standard_type_value", Bioactivity.standard_type, Bioactivity.standard_value)
Index("idx_bioactivity_pchembl", Bioactivity.pchembl_value)

