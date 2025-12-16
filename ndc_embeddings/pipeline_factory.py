"""Pipeline factory for creating Kedro pipelines from configuration files."""

import importlib
from pathlib import Path
from typing import Any, Dict, List, Callable

from kedro.pipeline import Pipeline, node
from omegaconf import OmegaConf, DictConfig
from pydantic import BaseModel, Field


class NodeConfig(BaseModel):
    """Configuration for a single pipeline node."""
    
    name: str = Field(..., description="Unique node name")
    func: str = Field(..., description="Fully qualified function name (e.g., 'module.submodule.function')")
    inputs: List[str] | str = Field(default_factory=list, description="Input dataset(s) or parameter(s)")
    outputs: List[str] | str = Field(default_factory=list, description="Output dataset(s)")
    tags: List[str] = Field(default_factory=list, description="Tags for the node")
    confirms: List[str] = Field(default_factory=list, description="Datasets that must exist before running")
    namespace: str | None = Field(default=None, description="Namespace for the node")


class PipelineConfig(BaseModel):
    """Configuration for a complete pipeline."""
    
    pipeline_name: str = Field(..., description="Unique pipeline name")
    namespace: str | None = Field(default=None, description="Namespace for all nodes in the pipeline")
    tags: List[str] = Field(default_factory=list, description="Tags for the entire pipeline")
    nodes: List[NodeConfig] = Field(..., description="List of node configurations")


class PipelineFactory:
    """Factory for creating Kedro pipelines from configuration."""
    
    @staticmethod
    def _import_function(func_path: str) -> Callable:
        """
        Dynamically import a function from its fully qualified path.
        
        Args:
            func_path: Fully qualified function path (e.g., 'module.submodule.function')
            
        Returns:
            The imported function
            
        Raises:
            ImportError: If the module or function cannot be imported
            AttributeError: If the function doesn't exist in the module
        """
        try:
            # Split the path into module and function name
            module_path, func_name = func_path.rsplit(".", 1)
            
            # Import the module
            module = importlib.import_module(module_path)
            
            # Get the function from the module
            func = getattr(module, func_name)
            
            return func
        except (ValueError, ImportError, AttributeError) as e:
            raise ImportError(f"Failed to import function '{func_path}': {e}")
    
    @staticmethod
    def _create_node_from_config(node_config: NodeConfig) -> node:
        """
        Create a Kedro node from a node configuration.
        
        Args:
            node_config: Node configuration
            
        Returns:
            Kedro node instance
        """
        # Import the function
        func = PipelineFactory._import_function(node_config.func)
        
        # Prepare inputs and outputs
        inputs = node_config.inputs if isinstance(node_config.inputs, list) else [node_config.inputs]
        outputs = node_config.outputs if isinstance(node_config.outputs, list) else [node_config.outputs]
        
        # Handle empty lists (convert to None for Kedro)
        inputs = inputs if inputs else None
        outputs = outputs if outputs else None
        
        # Create the node
        return node(
            func=func,
            inputs=inputs,
            outputs=outputs,
            name=node_config.name,
            tags=node_config.tags,
            confirms=node_config.confirms if node_config.confirms else None,
            namespace=node_config.namespace,
        )
    
    @staticmethod
    def create_pipeline_from_config(config: PipelineConfig) -> Pipeline:
        """
        Create a Kedro pipeline from a pipeline configuration.
        
        Args:
            config: Pipeline configuration
            
        Returns:
            Kedro Pipeline instance
        """
        # Create nodes from configuration
        nodes = [
            PipelineFactory._create_node_from_config(node_config)
            for node_config in config.nodes
        ]
        
        # Create the pipeline
        pipeline = Pipeline(nodes, tags=config.tags)
        
        return pipeline
    
    @staticmethod
    def load_pipeline_config(config_path: Path) -> PipelineConfig:
        """
        Load a pipeline configuration from a YAML file.
        
        Args:
            config_path: Path to the YAML configuration file
            
        Returns:
            PipelineConfig instance
        """
        # Load the YAML file with OmegaConf
        omega_conf = OmegaConf.load(config_path)
        
        # Convert to dict and validate with Pydantic
        config_dict = OmegaConf.to_container(omega_conf, resolve=True)
        
        return PipelineConfig(**config_dict)
    
    @staticmethod
    def load_pipelines_from_directory(config_dir: Path) -> Dict[str, Pipeline]:
        """
        Load all pipeline configurations from a directory.
        
        Args:
            config_dir: Directory containing pipeline YAML files
            
        Returns:
            Dictionary mapping pipeline names to Pipeline instances
        """
        pipelines = {}
        
        # Find all YAML files in the directory
        if not config_dir.exists():
            return pipelines
        
        for config_file in config_dir.glob("*.yml"):
            try:
                # Load the pipeline configuration
                config = PipelineFactory.load_pipeline_config(config_file)
                
                # Create the pipeline
                pipeline = PipelineFactory.create_pipeline_from_config(config)
                
                # Add to dictionary
                pipelines[config.pipeline_name] = pipeline
                
            except Exception as e:
                # Log error but continue loading other pipelines
                print(f"Warning: Failed to load pipeline from {config_file}: {e}")
        
        return pipelines
    
    @staticmethod
    def create_pipeline_from_dict(config_dict: Dict[str, Any]) -> Pipeline:
        """
        Create a pipeline directly from a dictionary.
        
        Args:
            config_dict: Pipeline configuration as a dictionary
            
        Returns:
            Kedro Pipeline instance
        """
        config = PipelineConfig(**config_dict)
        return PipelineFactory.create_pipeline_from_config(config)


def discover_pipelines(conf_path: Path) -> Dict[str, Pipeline]:
    """
    Discover and load all pipelines from the configuration directory.
    
    This is the main entry point for loading config-driven pipelines.
    
    Args:
        conf_path: Path to the conf directory
        
    Returns:
        Dictionary mapping pipeline names to Pipeline instances
    """
    # Look for pipelines in conf/base/pipelines/
    pipelines_dir = conf_path / "base" / "pipelines"
    
    return PipelineFactory.load_pipelines_from_directory(pipelines_dir)

