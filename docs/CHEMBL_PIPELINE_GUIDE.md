# ChEMBL Ingestion Pipeline Guide

This guide provides detailed information about the ChEMBL ingestion pipeline for target data, bioactivity measurements, and mechanism of action information.

## Overview

The ChEMBL pipeline maps NDC codes to ChEMBL molecule IDs via the RxNorm API, then queries ChEMBL for:
- **Mechanisms of Action**: How drugs work at the molecular level
- **Drug Indications**: Approved therapeutic uses
- **Bioactivity Data**: IC50, Ki, EC50, Kd measurements against human targets
- **Target Information**: Gene/protein targets with ChEMBL IDs

## Prerequisites

### 1. Install Dependencies

```bash
poetry add chembl-webresource-client
# or
poetry install
```

### 2. Run Prerequisite Pipelines

The ChEMBL pipeline requires:

**a) FDA NDC ingestion** (provides base drug data):
```bash
kedro run --pipeline fda_ndc_ingestion
```

**b) PubChem ingestion** (provides SMILES and compound identifiers):
```bash
kedro run --pipeline pubchem_ingestion
```

## Quick Start

### Test with Limited Drugs

For initial testing, it's recommended to process only a subset of drugs:

1. **Edit `conf/base/parameters.yml`:**
   ```yaml
   chembl:
     max_drugs_to_process: 10  # Process only 10 drugs
     max_activities_per_drug: 50  # Limit activities per drug
   ```

2. **Run the pipeline:**
   ```bash
   kedro run --pipeline chembl_ingestion
   ```

### Full Production Run

For complete ingestion of all available ChEMBL data:

1. **Edit `conf/base/parameters.yml`:**
   ```yaml
   chembl:
     max_drugs_to_process: null  # Process all drugs
     max_activities_per_drug: 100
   ```

2. **Run the pipeline:**
   ```bash
   kedro run --pipeline chembl_ingestion
   ```

   **Note:** Full processing can take several hours depending on the number of drugs in your database and API response times.

## Pipeline Configuration

### Parameters (`conf/base/parameters.yml`)

```yaml
chembl:
  # RxNorm API configuration
  rxnorm:
    base_url: "https://rxnav.nlm.nih.gov/REST/"
    rate_limit: 20  # requests per second
    timeout: 10
    retry_attempts: 3
    retry_delay: 1
  
  # ChEMBL API configuration
  api_base_url: "https://www.ebi.ac.uk/chembl/api/data"
  rate_limit: 10  # requests per second
  timeout: 30
  retry_attempts: 3
  batch_size: 50
  
  # Filtering options
  target_organism: "Homo sapiens"  # Only human targets
  min_pchembl_value: null  # Minimum pChEMBL value (null = no filter)
  activity_types:  # Activity types to include
    - IC50
    - EC50
    - Ki
    - Kd
  
  # Processing limits (for testing)
  max_drugs_to_process: null  # null = all, set to number for testing
  max_activities_per_drug: 100  # Limit bioactivities per drug
```

## Architecture

### Pipeline Flow

1. **Load Drugs and Compounds** (`load_drugs_and_compounds_for_mapping`)
   - Queries database for drugs with active compounds
   - Creates DataFrame with NDC codes, ingredient names, SMILES, InChIKeys

2. **Map NDC → ChEMBL via RxNorm** (`map_ndc_to_chembl_via_rxnorm`)
   - **Step A:** NDC → RxCUI (using RxNorm API)
   - **Step B:** RxCUI → Ingredient Name (using RxNorm API)
   - **Step C:** Ingredient Name → ChEMBL ID (using ChEMBL search)
   - Tracks success/failure for each step

3. **Search ChEMBL by Identifiers** (`search_chembl_by_identifiers`)
   - Alternative mapping for compounds with SMILES/InChIKey
   - Complements RxNorm mapping
   - Uses ChEMBL structure search

4. **Query ChEMBL Data** (parallel queries for different data types)
   - **Mechanisms:** `/mechanism` endpoint for mechanism of action
   - **Indications:** `/drug_indication` endpoint for approved indications
   - **Bioactivities:** `/activity` endpoint for IC50, Ki, EC50, Kd data
   - All queries filtered to human (Homo sapiens) targets

5. **Extract and Query Targets** (`extract_unique_target_ids`, `query_chembl_targets`)
   - Collects all unique target ChEMBL IDs from bioactivities and mechanisms
   - Queries `/target` endpoint for target details

6. **Link to Drugs** (linking functions for each data type)
   - Maps ChEMBL molecule IDs back to drug_id
   - Formats data for database insertion

7. **Save to Database** (save functions for each table)
   - **Targets:** Insert into `chembl_targets` table
   - **Bioactivities:** Insert into `bioactivities` table
   - **Mechanisms:** Insert into `mechanisms_of_action` table (source='chembl')
   - **Indications:** Insert into `indications` table (source='chembl')

## Mapping Strategy

### NDC → ChEMBL ID Mapping

The pipeline uses a three-step mapping process via RxNorm:

```
NDC Code → RxCUI → Ingredient Name → ChEMBL ID
```

**Example:**
```
NDC: 0002-8321-01
↓ (RxNorm)
RxCUI: 261778
↓ (RxNorm)
Ingredient: Atorvastatin
↓ (ChEMBL)
ChEMBL ID: CHEMBL1433
```

### Alternative Mapping

For compounds not found via RxNorm, the pipeline also searches ChEMBL directly using:
- **SMILES:** Most specific, used for structure matching
- **Name:** Fallback if SMILES not available

## Database Schema

### New Tables

#### `chembl_targets` Table

Stores gene/protein targets from ChEMBL:

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| chembl_id | String(20) | ChEMBL target ID (unique, indexed) |
| pref_name | String(500) | Preferred target name |
| target_type | String(100) | Type (SINGLE PROTEIN, PROTEIN COMPLEX, etc.) |
| organism | String(200) | Organism name |
| created_at | DateTime | Record creation timestamp |

#### `bioactivities` Table

Stores raw bioactivity measurements:

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| drug_id | Integer | Foreign key to drugs table (indexed) |
| target_id | Integer | Foreign key to chembl_targets table (indexed) |
| molecule_chembl_id | String(20) | ChEMBL molecule ID (indexed) |
| target_chembl_id | String(20) | ChEMBL target ID |
| standard_type | String(50) | Activity type: IC50, Ki, EC50, Kd (indexed) |
| standard_value | Float | Numeric measurement value |
| standard_units | String(50) | Units (nM, uM, etc.) |
| pchembl_value | Float | -log10 molar activity (indexed) |
| assay_type | String(100) | Assay type (Binding, Functional, etc.) |
| assay_description | Text | Description of assay |
| activity_comment | Text | Additional comments |
| source | String(100) | Data source ('chembl') |
| created_at | DateTime | Record creation timestamp |

### Updated Tables

**`mechanisms_of_action` table** now includes records with `source='chembl'`:
- Curated mechanisms from ChEMBL
- action_type (agonist, antagonist, inhibitor, etc.)
- Target names from ChEMBL

**`indications` table** now includes records with `source='chembl'`:
- Approved drug indications from ChEMBL
- indication_type='chembl_approved'
- Disease names from MeSH/EFO ontologies

## Data Types and Interpretation

### Bioactivity Types

- **IC50:** Half-maximal inhibitory concentration (lower = more potent)
- **EC50:** Half-maximal effective concentration
- **Ki:** Inhibition constant (affinity measurement)
- **Kd:** Dissociation constant (binding affinity)

### pChEMBL Value

A normalized measure of potency: `pChEMBL = -log10(molar IC50, XC50, EC50, AC50, Ki, Kd, or Potency)`

- **Higher values = more potent**
- Typically ranges from 4 to 11
- Values > 6 generally considered pharmacologically relevant

## Troubleshooting

### Issue: No drugs found for mapping

**Cause:** PubChem pipeline hasn't been run.

**Solution:**
```bash
kedro run --pipeline pubchem_ingestion
```

### Issue: Low mapping success rate

**Cause:** NDC codes not in RxNorm or ChEMBL IDs not found.

**Solution:**
- This is expected; not all drugs in FDA NDC have ChEMBL data
- Typical success rate: 30-50% depending on drug categories
- Check logs for specific mapping failures
- Consider lowering `min_pchembl_value` threshold

### Issue: API rate limit errors

**Cause:** Too many requests to RxNorm or ChEMBL APIs.

**Solution:**
- Reduce `rate_limit` in configuration
- Increase `retry_delay` and `retry_attempts`
- Process in smaller batches using `max_drugs_to_process`

### Issue: ChEMBL API timeout

**Cause:** Large queries or slow network.

**Solution:**
- Increase `timeout` value in configuration
- Reduce `max_activities_per_drug` to limit query size
- Check ChEMBL API status: https://www.ebi.ac.uk/chembl/

### Issue: No bioactivities found

**Cause:** Filters too restrictive or compound not in ChEMBL.

**Solution:**
- Set `min_pchembl_value: null` to remove potency filter
- Expand `activity_types` list
- Check if compound has human target data in ChEMBL

## Performance

### Typical Processing Times

- **Test run (10 drugs):** ~5-10 minutes
- **Small dataset (100 drugs):** ~30-60 minutes
- **Full run (1000+ drugs):** ~2-6 hours

**Factors affecting performance:**
- Number of drugs with active compounds
- RxNorm mapping success rate
- Number of bioactivities per drug
- API response times

### Resource Usage

- **Network:** Depends on number of API calls
- **Memory:** ~1-2 GB RAM
- **Disk:** Intermediate files ~100-500 MB

## Verification

After running the pipeline, verify the data:

```python
import pandas as pd
from ndc_embeddings.database.operations import DatabaseManager

# Connect to database
db = DatabaseManager("sqlite:///data/03_primary/drug_database.db")

with db.get_session() as session:
    from ndc_embeddings.database.schema import (
        ChEMBLTarget, Bioactivity, MechanismOfAction, Indication
    )
    
    # Check record counts
    target_count = session.query(ChEMBLTarget).count()
    bioactivity_count = session.query(Bioactivity).count()
    mechanism_count = session.query(MechanismOfAction).filter_by(source='chembl').count()
    indication_count = session.query(Indication).filter_by(source='chembl').count()
    
    print(f"ChEMBL Targets: {target_count}")
    print(f"Bioactivities: {bioactivity_count}")
    print(f"Mechanisms (ChEMBL): {mechanism_count}")
    print(f"Indications (ChEMBL): {indication_count}")
    
    # Sample bioactivity data
    sample_activities = session.query(Bioactivity).limit(5).all()
    for activity in sample_activities:
        print(f"\nDrug ID: {activity.drug_id}")
        print(f"Target: {activity.target_chembl_id}")
        print(f"Type: {activity.standard_type}")
        print(f"Value: {activity.standard_value} {activity.standard_units}")
        print(f"pChEMBL: {activity.pchembl_value}")
```

## Advanced Usage

### Custom Activity Type Filters

To collect different types of bioactivity data:

```yaml
chembl:
  activity_types:
    - IC50
    - EC50
    - Ki
    - Kd
    - GI50  # Growth inhibition
    - ED50  # Effective dose
```

### Minimum Potency Threshold

Filter only high-potency compounds:

```yaml
chembl:
  min_pchembl_value: 6.0  # Only activities with pChEMBL >= 6
```

### Multi-Organism Targets

Include targets from other organisms:

```yaml
chembl:
  target_organism: null  # Remove organism filter
  # Or specify different organism:
  # target_organism: "Mus musculus"
```

## Integration with Embeddings

ChEMBL data is automatically included in drug embeddings:

```bash
# Generate embeddings including ChEMBL data
kedro run --pipeline embedding
```

The embedding pipeline concatenates all drug information including:
- Mechanisms of action (from ChEMBL and DailyMed)
- Indications (from ChEMBL and DailyMed)
- Bioactivity summary statistics

## Data Quality Notes

- **Coverage:** Not all drugs have ChEMBL data
- **Mapping Success:** Typically 30-50% of NDC codes map to ChEMBL IDs
- **Bioactivity Availability:** Varies widely by drug
- **Human Target Focus:** Default filter to *Homo sapiens* targets only
- **Updates:** Rerun periodically to get latest ChEMBL data

## API References

- **RxNorm API:** https://rxnav.nlm.nih.gov/RxNormAPIs.html
- **ChEMBL API:** https://chembl.gitbook.io/chembl-interface-documentation/web-services
- **ChEMBL Web Resource Client:** https://github.com/chembl/chembl_webresource_client

## Support

For issues or questions:
1. Check the Kedro logs for detailed error messages
2. Review API status pages (RxNorm, ChEMBL)
3. Verify configuration in `parameters.yml`
4. Check prerequisite pipelines have been run
5. Consult `DATA_SOURCES.md` for additional context

## Example Queries

### Get all bioactivities for a specific drug

```python
from ndc_embeddings.database.operations import DatabaseManager
from ndc_embeddings.database.schema import Drug, Bioactivity

db = DatabaseManager("sqlite:///data/03_primary/drug_database.db")

with db.get_session() as session:
    drug = session.query(Drug).filter_by(ndc_code="0002-8321-01").first()
    
    if drug:
        activities = session.query(Bioactivity).filter_by(drug_id=drug.id).all()
        
        for activity in activities:
            print(f"{activity.standard_type}: {activity.standard_value} {activity.standard_units}")
```

### Find drugs targeting a specific protein

```python
from ndc_embeddings.database.schema import ChEMBLTarget, Bioactivity, Drug

with db.get_session() as session:
    # Find target
    target = session.query(ChEMBLTarget).filter(
        ChEMBLTarget.pref_name.like('%Acetylcholinesterase%')
    ).first()
    
    if target:
        # Get all drugs with bioactivity against this target
        activities = session.query(Bioactivity).filter_by(target_id=target.id).all()
        drug_ids = {a.drug_id for a in activities}
        
        drugs = session.query(Drug).filter(Drug.id.in_(drug_ids)).all()
        for drug in drugs:
            print(f"{drug.brand_name} ({drug.generic_name})")
```

