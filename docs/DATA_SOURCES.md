# Data Sources and Integration Status

This document tracks all data types we're integrating for the comprehensive drug database.

## Overview

The goal is to create a complete drug profile containing:
1. ✅ NDC record (basic drug info)
2. ✅ Active compound(s) with chemical structures
3. 🔄 Compound scaffolds/structures (SMILES, InChI)
4. ✅ Brief description of what it does and where it's used (indications)
5. 🔄 Mechanism of action
6. ✅ Contraindications
7. 🔄 References in literature and clinical trials

**Legend:**
- ✅ Implemented
- 🔄 Planned
- 🚧 In Progress
- ❌ Blocked/Issues

---

## Data Type 1: NDC Records (Basic Drug Information)

**Status:** ✅ **IMPLEMENTED**

### What It Provides
- NDC codes (National Drug Code)
- Brand names and generic names
- Product type (prescription, OTC, etc.)
- Dosage form (tablet, capsule, injection, etc.)
- Route of administration (oral, IV, topical, etc.)
- Manufacturer/labeler information
- Marketing status and dates

### Data Source
- **Source:** FDA National Drug Code Directory
- **URL:** https://download.open.fda.gov/drug/ndc/
- **API/Format:** JSON (bulk download)
- **Documentation:** https://open.fda.gov/apis/drug/ndc/
- **Update Frequency:** Daily
- **Authentication:** None required
- **Cost:** Free

### Integration Status
- ✅ Pipeline implemented: `fda_ndc_ingestion`
- ✅ Parser: `src/ndc_embeddings/pipelines/ingestion/sources/fda_ndc.py`
- ✅ Database schema: `Drug` table
- ✅ Configuration: `conf/base/pipelines/fda_ndc_ingestion.yml`

### Database Tables
- `drugs` - Core drug information

---

## Data Type 2: Active Compounds & Chemical Structures

**Status:** ✅ **IMPLEMENTED**

### What It Provides
- Active ingredient names
- Chemical structures (SMILES notation)
- InChI and InChI Key identifiers
- Molecular formulas
- Molecular weight
- CAS registry numbers
- PubChem CID identifiers
- ChEMBL identifiers

### Data Sources

#### Primary: PubChem
- **Source:** PubChem (NIH/NLM)
- **URL:** https://pubchem.ncbi.nlm.nih.gov/
- **API:** PubChem PUG REST API
- **Endpoint:** https://pubchem.ncbi.nlm.nih.gov/rest/pug/
- **Documentation:** https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest
- **Update Frequency:** Weekly
- **Authentication:** None required (rate limits apply)
- **Cost:** Free
- **Rate Limit:** 5 requests/second, 400 requests/minute

**Pipeline:** `pubchem_ingestion`

**Implementation:**
- ✅ PubChem API client with rate limiting
- ✅ Name-based CID lookup
- ✅ Batch compound data retrieval
- ✅ SMILES, InChI, molecular properties parsing
- ✅ Automatic linking to drugs via ingredient names
- ✅ Storage in active_compounds table

**Usage:**
```bash
kedro run --pipeline pubchem_ingestion
```

#### Secondary: ChEMBL
- **Source:** ChEMBL (EMBL-EBI)
- **URL:** https://www.ebi.ac.uk/chembl/
- **API:** ChEMBL Web Services
- **Endpoint:** https://www.ebi.ac.uk/chembl/api/data/
- **Documentation:** https://chembl.gitbook.io/chembl-interface-documentation/web-services
- **Update Frequency:** Quarterly releases
- **Authentication:** None required
- **Cost:** Free

### Integration Status
- ✅ Schema: `active_compounds` table exists
- ✅ Pipeline: `conf/base/pipelines/pubchem_ingestion.yml`
- ✅ Parser: `src/ndc_embeddings/pipelines/ingestion/sources/pubchem.py`
- ✅ Configuration: `conf/base/parameters.yml` (pubchem section)
- ✅ Database operations: Bulk upsert with drug linking
- ✅ Molecular embeddings: ChemBERTa and MolBERT support

### Database Tables
- `active_compounds` - Active ingredients with structures

### Implementation Notes
- ✅ Extracts unique ingredient names from FDA NDC raw data
- ✅ Queries PubChem PUG-REST API with rate limiting (5 req/s, 400 req/min)
- ✅ Handles exact and ambiguous matches
- ✅ Fetches: SMILES, InChI, InChI Key, molecular formula, molecular weight
- ✅ Stores PubChem CID for cross-referencing
- ✅ Links compounds to multiple drugs via ingredient name matching
- ⚠️ Currently uses first match for ambiguous results (future: add disambiguation)
- ⚠️ Requires FDA NDC data to be ingested first

### Molecular Embeddings

**Status:** ✅ **IMPLEMENTED**

Additional pipeline for generating embeddings from SMILES strings:

**Pipeline:** `molecular_embedding`

**Providers:**
- ✅ ChemBERTa (`seyonec/ChemBERTa-zinc-base-v1`) - Recommended
- ✅ MolBERT (compatible models)
- ✅ Mock provider for testing

**Features:**
- 768-dimensional embeddings from SMILES
- Batch processing for efficiency
- GPU/CPU support
- JSONL output format
- Optional torch dependencies: `pip install ndc-embeddings[torch]`

**Usage:**
```bash
# After running pubchem_ingestion
kedro run --pipeline molecular_embedding
```

---

## Data Type 3: Drug Descriptions & Indications

**Status:** ✅ **IMPLEMENTED** (DailyMed)

### What It Provides
- Brief description of drug purpose
- Approved indications (what it treats)
- Therapeutic areas
- Condition/disease information
- Usage instructions
- Patient population

### Data Sources

#### Primary: DailyMed (FDA)
- **Source:** DailyMed Drug Label Repository (NLM)
- **URL:** https://dailymed.nlm.nih.gov/
- **API:** DailyMed REST API
- **Endpoint:** https://dailymed.nlm.nih.gov/dailymed/services/
- **Documentation:** https://dailymed.nlm.nih.gov/dailymed/app-support-web-services.cfm
- **Update Frequency:** Daily
- **Authentication:** None required
- **Cost:** Free

**Data Available:**
- Indications and usage section from labels
- Dosage and administration
- Full prescribing information

#### Secondary: DrugBank
- **Source:** DrugBank Database
- **URL:** https://go.drugbank.com/
- **API:** DrugBank API (requires license)
- **Documentation:** https://docs.drugbank.com/
- **Update Frequency:** Quarterly
- **Authentication:** API key required
- **Cost:** Commercial license required for API
- **Alternative:** Open Data downloads (limited, academic use only)

#### Tertiary: RxNorm (NLM)
- **Source:** RxNorm (NLM)
- **URL:** https://www.nlm.nih.gov/research/umls/rxnorm/
- **API:** RxNorm API
- **Endpoint:** https://rxnav.nlm.nih.gov/
- **Documentation:** https://rxnav.nlm.nih.gov/RxNormAPIs.html
- **Update Frequency:** Monthly
- **Authentication:** UMLS license (free)
- **Cost:** Free

### Integration Status
- ✅ Schema ready: `indications` table exists
- ✅ Pipeline implemented: `dailymed_ingestion`
- ✅ Parser: `src/ndc_embeddings/pipelines/ingestion/sources/dailymed.py`
- ✅ Configuration: `conf/base/pipelines/dailymed_ingestion.yml`

### Database Tables
- `indications` - What the drug treats

### Implementation Notes
- Start with DailyMed (free, comprehensive labels)
- Parse indication sections from structured product labels (SPL)
- Extract condition names and therapeutic areas
- Validate against MeSH or SNOMED CT if possible

---

## Data Type 4: Mechanism of Action

**Status:** 🔄 **PLANNED**

### What It Provides
- How the drug works (mechanism description)
- Molecular targets (receptors, enzymes, proteins)
- Biological pathways affected
- Pharmacodynamics
- Pharmacokinetics

### Data Sources

#### Primary: DrugBank
- **Source:** DrugBank Database
- **Status:** Commercial license required for comprehensive data
- **Free Alternative:** DrugBank Open Data
  - URL: https://go.drugbank.com/releases/latest#open-data
  - Format: XML/CSV downloads
  - License: Academic/research use only
  - Contains: Basic mechanism info for ~13,000 drugs

#### Secondary: ChEMBL
- **Source:** ChEMBL Target Data
- **URL:** https://www.ebi.ac.uk/chembl/
- **API:** Free
- **Data:** Drug-target interactions, bioassay data

#### Tertiary: DailyMed
- **Source:** "Clinical Pharmacology" section from labels
- **URL:** https://dailymed.nlm.nih.gov/
- **API:** Free
- **Data:** Mechanism sections from FDA labels

#### Additional: PubMed Literature
- **Source:** Extract from research papers
- **URL:** https://www.ncbi.nlm.nih.gov/pubmed/
- **API:** E-utilities (free)
- **Method:** Query for "[drug name] AND mechanism of action"

### Integration Status
- 🔄 Schema ready: `mechanisms_of_action` table exists
- 🔄 Pipeline: Not yet implemented
- 🔄 Parser: Not yet implemented
- 🔄 Configuration: Not yet created

### Database Tables
- `mechanisms_of_action` - How drugs work

### Implementation Notes
- Combine multiple sources for comprehensive coverage
- Start with DailyMed (free, immediate)
- Add ChEMBL target data (free, structured)
- Consider DrugBank Open Data for research use
- Use LLM to extract/standardize mechanism text

---

## Data Type 5: Contraindications

**Status:** ✅ **IMPLEMENTED** (DailyMed)

### What It Provides
- Absolute contraindications (must not use)
- Relative contraindications (use with caution)
- Drug-drug interactions
- Drug-disease interactions
- Pregnancy/lactation warnings
- Age restrictions
- Allergy information

### Data Sources

#### Primary: DailyMed (FDA Labels)
- **Source:** DailyMed Drug Labels
- **URL:** https://dailymed.nlm.nih.gov/
- **API:** Free
- **Sections:**
  - Contraindications
  - Warnings and Precautions
  - Drug Interactions
  - Use in Specific Populations

#### Secondary: DrugBank Interactions
- **Source:** DrugBank
- **Data:** Drug-drug interactions
- **Format:** Open Data XML/CSV or API (paid)

#### Tertiary: RxNorm/MED-RT
- **Source:** Medication Reference Terminology (MED-RT)
- **URL:** https://www.nlm.nih.gov/research/umls/sourcereleasedocs/current/MED-RT/
- **API:** RxNav APIs
- **Data:** Contraindications, interactions

### Integration Status
- ✅ Schema ready: `contraindications` table exists
- ✅ Pipeline implemented: `dailymed_ingestion`
- ✅ Parser: `src/ndc_embeddings/pipelines/ingestion/sources/dailymed.py`
- ✅ Configuration: `conf/base/pipelines/dailymed_ingestion.yml`

### Database Tables
- `contraindications` - When not to use drugs

### Implementation Notes
- ✅ Parse structured sections from DailyMed labels (LOINC code 34070-3)
- ✅ Categorize by severity (absolute/relative/precaution)
- ✅ Extract section text content
- ✅ Link to drugs via NDC code matching

---

## Data Type 6: Compound Scaffolds/Structures (Advanced)

**Status:** 🔄 **PLANNED**

### What It Provides
- Core chemical scaffolds
- Functional groups
- Structural fragments
- Pharmacophore features
- Structure-activity relationships

### Data Sources

#### Primary: PubChem
- **Source:** PubChem Compound Database
- **API:** PUG REST
- **Data:** 2D/3D structures, structural keys

#### Secondary: ChEMBL
- **Source:** ChEMBL
- **API:** Free
- **Data:** Bemis-Murcko scaffolds, structural alerts

#### Tools: RDKit
- **Source:** RDKit (cheminformatics library)
- **URL:** https://www.rdkit.org/
- **Usage:** Analyze SMILES to extract scaffolds
- **Method:** 
  - Bemis-Murcko scaffolds
  - Murcko frameworks
  - Structural keys/fingerprints

### Integration Status
- 🔄 Schema: Could extend `active_compounds` or create `compound_scaffolds` table
- 🔄 Pipeline: Not yet implemented
- 🔄 Parser: Requires RDKit integration
- 🔄 Configuration: Not yet created

### Database Tables
- `active_compounds` (extend with scaffold fields)
- OR new `compound_scaffolds` table

### Implementation Notes
- Requires RDKit library for scaffold analysis
- Process SMILES strings from active_compounds
- Extract and store core scaffolds
- Could be a separate pipeline that runs after PubChem ingestion

---

## Data Type 7: Literature & Clinical Trial References

**Status:** 🔄 **PLANNED**

### What It Provides
- Research paper citations
- PubMed IDs (PMIDs)
- DOIs
- Clinical trial identifiers
- Study results and outcomes
- Publication dates
- Author information

### Data Sources

#### Primary: PubMed (NCBI)
- **Source:** PubMed Database
- **URL:** https://pubmed.ncbi.nlm.nih.gov/
- **API:** E-utilities (Entrez Programming Utilities)
- **Endpoint:** https://eutils.ncbi.nlm.nih.gov/entrez/eutils/
- **Documentation:** https://www.ncbi.nlm.nih.gov/books/NBK25501/
- **Update Frequency:** Daily
- **Authentication:** API key recommended (free)
- **Cost:** Free
- **Rate Limit:** 3 requests/second (without key), 10/second (with key)

**Query Strategy:**
- Search by drug name: `"[drug name]"[Title/Abstract]`
- Search by compound: `"[compound name]"[MeSH Terms]`
- Filter by article types: Clinical Trial, Review, Meta-Analysis

#### Secondary: ClinicalTrials.gov
- **Source:** ClinicalTrials.gov (NIH)
- **URL:** https://clinicaltrials.gov/
- **API:** ClinicalTrials.gov API v2
- **Endpoint:** https://clinicaltrials.gov/api/v2/
- **Documentation:** https://clinicaltrials.gov/data-api/api
- **Update Frequency:** Daily
- **Authentication:** None required
- **Cost:** Free
- **Rate Limit:** 300 requests/minute

**Data Available:**
- Trial NCT numbers
- Study titles and descriptions
- Conditions studied
- Interventions (drugs tested)
- Study phases
- Results and outcomes
- Publications linked to trials

#### Tertiary: Europe PMC
- **Source:** Europe PubMed Central
- **URL:** https://europepmc.org/
- **API:** Europe PMC RESTful Web Service
- **Documentation:** https://europepmc.org/RestfulWebService
- **Cost:** Free
- **Data:** Broader coverage including preprints, patents

### Integration Status
- 🔄 Schema ready: `references` table exists
- 🔄 Pipeline: Not yet implemented
- 🔄 Parser: Not yet implemented
- 🔄 Configuration: Not yet created

### Database Tables
- `references` - Literature and clinical trials

### Implementation Notes
- Query PubMed for each drug (by name and active ingredients)
- Limit to most relevant articles (sort by relevance/date)
- Store top N papers per drug (configurable)
- Extract PMIDs, titles, authors, journals, DOIs
- Query ClinicalTrials.gov for each drug
- Store NCT numbers and link to trials
- Consider rate limits and batch processing
- May need to throttle requests or cache results

---

## Data Type 8: FDA Drug Labels (Comprehensive)

**Status:** 🔄 **PLANNED** (Extension of existing data)

### What It Provides
- Full structured product labels (SPL)
- All label sections:
  - Indications and Usage
  - Dosage and Administration
  - Contraindications
  - Warnings and Precautions
  - Adverse Reactions
  - Drug Interactions
  - Use in Specific Populations
  - Clinical Pharmacology
  - Nonclinical Toxicology
  - Clinical Studies

### Data Sources

#### Primary: DailyMed
- **Source:** DailyMed
- **URL:** https://dailymed.nlm.nih.gov/
- **API:** DailyMed Web Services
- **Format:** Structured Product Labeling (SPL) XML
- **Documentation:** https://dailymed.nlm.nih.gov/dailymed/app-support-web-services.cfm
- **Cost:** Free

#### Secondary: FDA openFDA Drug Labels
- **Source:** openFDA
- **URL:** https://open.fda.gov/apis/drug/label/
- **API:** openFDA API
- **Format:** JSON
- **Documentation:** https://open.fda.gov/apis/drug/label/
- **Cost:** Free

### Integration Status
- 🔄 Could extend existing FDA ingestion or create separate pipeline
- 🔄 Schema: Could add `drug_labels` table for full text
- 🔄 Pipeline: Not yet implemented

### Implementation Notes
- Link labels to drugs via NDC or drug name
- Parse SPL XML sections into structured data
- Could feed mechanism, contraindications, indications tables
- Consider storing full label text for reference

---

## Integration Priority & Roadmap

### Phase 1: Foundation (✅ COMPLETE)
1. ✅ FDA NDC basic drug info
2. ✅ Database schema for all data types
3. ✅ Embedding architecture

### Phase 2: Chemical Data (✅ COMPLETE)
1. ✅ **PubChem integration** - Active compounds & structures
   - SMILES, InChI, molecular properties
   - Rate-limited API client
   - Automatic linking to drugs
   - Complete implementation

2. ✅ **Molecular embeddings** - ChemBERTa/MolBERT
   - 768-dimensional SMILES embeddings
   - Optional torch dependencies
   - Batch processing with GPU support
   - Complete implementation

3. 🔄 **RDKit setup** - Scaffold analysis
   - Optional dependency included
   - Future: Bemis-Murcko scaffold extraction
   - Future: Structural fingerprints

### Phase 3: Clinical Data
1. 🔄 **DailyMed integration** - Labels, indications, contraindications
   - High priority
   - Free API
   - Multiple data types in one source
   - Rich clinical information

### Phase 4: Literature
1. 🔄 **PubMed integration** - Research papers
   - Medium priority
   - Free API
   - Requires careful query design

2. 🔄 **ClinicalTrials.gov** - Clinical trials
   - Medium priority
   - Free API
   - Complements PubMed

### Phase 5: Enhanced Data
1. 🔄 **ChEMBL integration** - Target data, bioactivity
   - Lower priority
   - Free but complex API
   - Advanced use cases

2. 🔄 **DrugBank** - Comprehensive mechanism data
   - Lower priority (licensing complexity)
   - Consider open data alternative

---

## API Key Requirements Summary

| Data Source | API Key Required | Cost | Registration |
|-------------|------------------|------|--------------|
| FDA NDC | ❌ No | Free | None |
| PubChem | ❌ No | Free | None (rate limits) |
| ChEMBL | ❌ No | Free | None |
| DailyMed | ❌ No | Free | None |
| PubMed | ⚠️ Recommended | Free | NCBI account (free) |
| ClinicalTrials.gov | ❌ No | Free | None |
| RxNorm | ⚠️ UMLS License | Free | UTS account (free) |
| DrugBank (Full) | ✅ Yes | Commercial | Paid license |
| DrugBank (Open) | ❌ No | Free | Academic use only |

**Legend:**
- ❌ No key needed
- ⚠️ Key recommended but optional
- ✅ Key required

---

## Next Implementation Steps

1. ✅ **PubChem Pipeline** (COMPLETE)
   - ✅ Created `pubchem_ingestion.py` with PubChemClient
   - ✅ Implemented name search and batch retrieval
   - ✅ Parsed SMILES, InChI, molecular properties
   - ✅ Created pipeline configuration
   - ✅ Tested and validated

2. ✅ **Molecular Embeddings Pipeline** (COMPLETE)
   - ✅ ChemBERTa provider with Hugging Face
   - ✅ MolBERT provider support
   - ✅ Optional torch dependencies
   - ✅ JSONL export format
   - ✅ Created pipeline configuration

3. **DailyMed Pipeline** (Next Priority)
   - Create `dailymed_ingestion.py` parser
   - Parse SPL XML format
   - Extract indications, contraindications, mechanisms
   - Create pipeline config
   - Link to drugs via NDC/name

3. **PubMed Pipeline**
   - Create `pubmed_ingestion.py` parser
   - Implement search queries
   - Parse PubMed XML responses
   - Handle rate limiting
   - Create pipeline config

4. **Testing & Validation**
   - Test each pipeline independently
   - Validate data quality
   - Check linking between sources
   - Monitor API rate limits

---

## Data Quality Considerations

- **Data Linking:** Match records across sources by NDC, drug name, CAS number, etc.
- **Name Variations:** Handle brand names, generic names, synonyms
- **Data Currency:** Track when data was last updated from each source
- **Completeness:** Not all drugs have data in all sources
- **Validation:** Verify chemical structures (SMILES validity)
- **Deduplication:** Handle same data from multiple sources
- **Source Provenance:** Track which source provided each piece of data

---

## License Compliance

- ✅ **FDA/NLM Sources:** Public domain (US government)
- ✅ **PubChem/PubMed:** Public domain, attribution appreciated
- ✅ **ChEMBL:** CC BY-SA 3.0 (attribution required)
- ✅ **ClinicalTrials.gov:** Public domain
- ⚠️ **DrugBank Open Data:** Academic/research use only
- ❌ **DrugBank Full:** Commercial license required

Always review and comply with terms of use for each data source.

