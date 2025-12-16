# FDA NDC Drug Database with Embeddings

An extensible drug database system that ingests FDA NDC data and additional drug information from multiple sources, stores it in SQLite, and generates embeddings output to JSONL files using a Kedro-based pipeline architecture with config-driven pipeline creation.

## Features

- **Extensible Ingestion Architecture**: Easily add new data sources with a simple base class interface
- **Config-Driven Pipelines**: Define pipelines in YAML configs, created dynamically at runtime
- **Multiple Data Types**: Store active compounds (with SMILES structures), mechanisms of action, indications, contraindications, and literature references
- **API-Agnostic Embeddings**: Pluggable embedding providers (Gemini, Grok, OpenAI, etc.)
- **JSONL Output**: Final embeddings exported to JSONL format for easy consumption
- **UV Package Management**: Modern, fast Python package management

## Architecture

### Technology Stack

- **UV**: Python environment and dependency management
- **Kedro**: Pipeline orchestration
- **OmegaConf**: Configuration management
- **SQLAlchemy**: Database ORM
- **SQLite**: Local database storage
- **Pydantic**: Data validation

### Project Structure

```
ndc_embeddings/
├── conf/
│   ├── base/
│   │   ├── catalog.yml           # Kedro data catalog
│   │   ├── parameters.yml        # Global parameters
│   │   └── pipelines/            # Pipeline configurations (YAML)
│   │       ├── fda_ndc_ingestion.yml
│   │       └── embedding.yml
│   └── local/
│       └── credentials.yml       # API keys (gitignored)
├── src/ndc_embeddings/
│   ├── pipelines/
│   │   ├── ingestion/
│   │   │   ├── base.py          # Base ingestion classes
│   │   │   ├── nodes.py         # Generic ingestion nodes
│   │   │   └── sources/         # Source-specific parsers
│   │   │       └── fda_ndc.py
│   │   └── embedding/
│   │       ├── base.py          # Embedding provider interface
│   │       └── nodes.py         # Embedding generation nodes
│   ├── database/
│   │   ├── schema.py            # SQLAlchemy models
│   │   └── operations.py        # Database helper functions
│   ├── pipeline_factory.py      # Config-driven pipeline factory
│   ├── hooks.py                 # Kedro hooks
│   └── settings.py              # Kedro settings
├── data/
│   ├── 01_raw/                  # Raw downloaded data
│   ├── 02_intermediate/         # Processed data
│   ├── 03_primary/              # SQLite database
│   └── 08_reporting/            # Final JSONL embeddings
└── pyproject.toml
```

## Setup

### Prerequisites

- Python 3.11 or higher
- UV package manager ([installation guide](https://github.com/astral-sh/uv))

### Installation

1. **Clone the repository**:
   ```bash
   cd /path/to/ndc_embeddings
   ```

2. **Install dependencies with UV**:
   ```bash
   uv sync
   ```

3. **Activate the virtual environment**:
   ```bash
   poetry shell
   # or source .venv/bin/activate
   ```

4. **Configure credentials** (optional for embedding providers):
   ```bash
   # Edit conf/local/credentials.yml
   # Add your API keys for embedding providers
   ```

## Usage

### Running Pipelines

The project uses Kedro for pipeline orchestration. All pipelines are defined in YAML configuration files under `conf/base/pipelines/`.

#### 1. Ingest FDA NDC Data

Download and parse FDA NDC drug data into the database:

```bash
kedro run --pipeline fda_ndc_ingestion
```

This pipeline will:
- Download the FDA NDC ZIP file
- Extract and parse the JSON data
- Load drug records into the SQLite database

#### 2. Ingest PubChem Chemical Structures

Fetch SMILES and chemical properties for active ingredients:

```bash
kedro run --pipeline pubchem_ingestion
```

This pipeline will:
- Extract unique active ingredient names from drugs
- Look up PubChem CIDs via name search
- Fetch SMILES, InChI, and molecular properties
- Link compounds to drugs and save to database

#### 3. Ingest DailyMed Drug Labels

Download and parse DailyMed Structured Product Labeling (SPL) files:

```bash
kedro run --pipeline dailymed_ingestion
```

This pipeline will:
- Download DailyMed SPL bulk archives (human prescription drugs)
- Extract and parse XML files
- Extract drug label sections using LOINC codes:
  - Indications and Usage (34067-9)
  - Contraindications (34070-3)
  - Warnings and Precautions (34072-9)
  - Adverse Reactions (34084-4)
- Link labels to drugs via NDC codes
- Populate indications and contraindications tables

**Note:** This pipeline processes large archives (~10-15 GB total). For testing, you can limit the number of files processed by setting `max_files` in `conf/base/parameters.yml`:

```yaml
dailymed:
  max_files: 100  # Process only 100 files for testing
```

#### 4. Generate Text Embeddings

Create embeddings from drug text data and export to JSONL:

```bash
kedro run --pipeline embedding
```

This pipeline will:
- Load drugs from the database
- Create text representations combining all drug info
- Generate embeddings using the configured provider
- Save embeddings to `data/08_reporting/embeddings.jsonl`

#### 5. Generate Molecular Embeddings

Create embeddings from SMILES strings using chemical language models:

```bash
kedro run --pipeline molecular_embedding
```

This pipeline will:
- Load compounds with SMILES from the database
- Generate embeddings using ChemBERTa or MolBERT
- Export to `data/08_reporting/molecular_embeddings.jsonl`

**Note:** Molecular embeddings require optional torch dependencies:
```bash
pip install ndc-embeddings[torch]
# or with uv:
uv pip install -e ".[torch]"
```

#### 6. Run All Pipelines

Execute the complete workflow:

```bash
kedro run
```

### Configuration

#### PubChem Settings

Edit `conf/base/parameters.yml` to configure PubChem API behavior:

```yaml
pubchem:
  batch_size: 100
  rate_limit: 5  # requests per second
  retry_attempts: 3
  timeout: 10
```

#### Text Embedding Provider

Edit `conf/base/parameters.yml` to configure the text embedding provider:

```yaml
embedding:
  provider: "mock"  # Options: gemini, grok, openai, mock
  model: "text-embedding-004"
  batch_size: 100
  output_path: "data/08_reporting/embeddings.jsonl"
```

For production use, set your API key in `conf/local/credentials.yml`:

```yaml
embedding:
  api_key: "your-api-key-here"
```

Then update the provider in `parameters.yml`:

```yaml
embedding:
  provider: "gemini"  # or "grok", "openai", etc.
```

#### Molecular Embedding Provider

Edit `conf/base/parameters.yml` to configure molecular embeddings:

```yaml
molecular_embedding:
  provider: "chemberta"  # Options: chemberta, molbert, mock
  model_name: "seyonec/ChemBERTa-zinc-base-v1"
  batch_size: 32
  device: "cpu"  # Options: cpu, cuda, mps
  output_path: "data/08_reporting/molecular_embeddings.jsonl"
```

**Available Models:**
- `seyonec/ChemBERTa-zinc-base-v1` - Trained on ZINC15 dataset (recommended)
- Custom ChemBERTa or MolBERT models from Hugging Face

## Adding New Data Sources

The architecture is designed to be extensible. Here's how to add a new data source:

### 1. Create a Source Parser

Create a new file in `src/ndc_embeddings/pipelines/ingestion/sources/`:

```python
# src/ndc_embeddings/pipelines/ingestion/sources/my_source.py

import pandas as pd
from ndc_embeddings.pipelines.ingestion.base import APIIngestionSource, SourceConfig

class MyDataSource(APIIngestionSource):
    def fetch(self):
        # Fetch data from your source
        response = requests.get(self.config.url, headers=self._get_headers())
        return response.json()
    
    def parse(self, raw_data):
        # Parse into DataFrame
        records = []
        for item in raw_data['results']:
            records.append({
                'name': item['name'],
                'value': item['value'],
            })
        return pd.DataFrame(records)
    
    def validate(self, parsed_data):
        # Validate the data
        required_columns = ['name', 'value']
        if not all(col in parsed_data.columns for col in required_columns):
            raise ValueError("Missing required columns")
        return True
```

### 2. Create Pipeline Nodes

Add node functions for your source:

```python
def load_my_data(config: dict) -> pd.DataFrame:
    source_config = SourceConfig(**config)
    source = MyDataSource(source_config)
    return source.ingest()
```

### 3. Define Pipeline Configuration

Create a YAML config in `conf/base/pipelines/my_source_ingestion.yml`:

```yaml
pipeline_name: my_source_ingestion
tags:
  - ingestion
  - my_source

nodes:
  - name: ingest_my_source
    func: ndc_embeddings.pipelines.ingestion.sources.my_source.load_my_data
    inputs: params:my_source
    outputs: my_source_data
    tags:
      - load
  
  - name: save_to_database
    func: ndc_embeddings.pipelines.ingestion.nodes.save_to_database
    inputs:
      - my_source_data
      - drug_database
    outputs: my_source_record_count
    tags:
      - database
```

### 4. Add Configuration

Add parameters to `conf/base/parameters.yml`:

```yaml
my_source:
  url: "https://api.example.com/data"
  batch_size: 100
```

Add data catalog entries to `conf/base/catalog.yml`:

```yaml
my_source_data:
  type: kedro_datasets.pandas.ParquetDataset
  filepath: data/02_intermediate/my_source_data.parquet

my_source_record_count:
  type: kedro_datasets.pickle.PickleDataset
  filepath: data/02_intermediate/my_source_record_count.pkl
```

### 5. Run Your Pipeline

```bash
kedro run --pipeline my_source_ingestion
```

The pipeline factory will automatically discover and register your pipeline!

## Database Schema

The SQLite database contains the following tables:

- **drugs**: Core drug information (NDC code, names, manufacturer, etc.)
- **active_compounds**: Active ingredients with SMILES structures
- **mechanisms_of_action**: How drugs work (targets, pathways)
- **indications**: What drugs treat (conditions, therapeutic areas)
- **contraindications**: When drugs shouldn't be used
- **references**: Literature and clinical trial links (PubMed, ClinicalTrials.gov)
- **ndc_records**: Raw FDA NDC JSON data

See `src/ndc_embeddings/database/schema.py` for the complete schema.

## Output Format

The final embeddings are saved in JSONL format (one JSON object per line):

```json
{"drug_id": 1, "ndc_code": "12345-678-90", "embedding": [0.1, 0.2, ...], "metadata": {"brand_name": "Example Drug", "generic_name": "exampleine"}}
{"drug_id": 2, "ndc_code": "98765-432-10", "embedding": [0.3, 0.4, ...], "metadata": {"brand_name": "Another Drug", "generic_name": "anotherine"}}
```

Each line contains:
- `drug_id`: Database ID
- `ndc_code`: National Drug Code
- `embedding`: Vector representation (list of floats)
- `metadata`: Additional drug information

## Development

### Project Structure Philosophy

- **Config-Driven**: Pipelines are defined in YAML, not code
- **Modular**: Each data source is independent
- **Extensible**: Easy to add new sources and embedding providers
- **Type-Safe**: Pydantic models for validation
- **Observable**: Rich console output for monitoring

### Adding Embedding Providers

To add a new embedding provider, subclass `EmbeddingProvider` in `src/ndc_embeddings/pipelines/embedding/base.py`:

```python
class MyEmbedder(EmbeddingProvider):
    def embed_text(self, text: str) -> List[float]:
        # Call your API
        response = my_api.embed(text, model=self.model)
        return response.embedding
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        # Batch processing
        return [self.embed_text(text) for text in texts]
```

Register it in the `create_embedder` factory:

```python
provider_map = {
    "gemini": GeminiEmbedder,
    "grok": GrokEmbedder,
    "openai": OpenAIEmbedder,
    "my_provider": MyEmbedder,  # Add your provider
    "mock": MockEmbedder,
}
```

## Data Sources

The system is designed to integrate multiple data sources to build comprehensive drug profiles. See **[DATA_SOURCES.md](DATA_SOURCES.md)** for detailed information about:

- All planned data types and their sources
- Integration status for each data type
- API documentation and requirements
- Implementation priorities and roadmap
- API key requirements
- License compliance information

### Current Status
- ✅ **FDA NDC** - Basic drug information (IMPLEMENTED)
- ✅ **PubChem** - Chemical structures and SMILES (IMPLEMENTED)
- ✅ **Molecular Embeddings** - ChemBERTa/MolBERT embeddings (IMPLEMENTED)
- ✅ **DailyMed** - Drug labels, indications, contraindications (IMPLEMENTED)
- 🔄 **PubMed** - Literature references (PLANNED)
- 🔄 **ClinicalTrials.gov** - Clinical trials (PLANNED)
- ✅ **ChEMBL** - Target data, bioactivity measurements (IC50, Ki, EC50, Kd), and mechanisms via RxNorm mapping

Each data source will have its own ingestion pipeline following the same config-driven pattern.

## Installing Optional Dependencies

### Molecular Embeddings (Torch)

To use molecular embedding features with ChemBERTa or MolBERT:

```bash
# With pip
pip install ndc-embeddings[torch]

# With uv
uv pip install -e ".[torch]"
```

This installs:
- `torch` - PyTorch framework
- `transformers` - Hugging Face transformers library
- `rdkit` - Chemistry toolkit for molecular operations

Without these dependencies, you can still use the `mock` provider for testing.

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]

