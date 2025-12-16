"""Kedro hooks for registering config-driven pipelines."""

from pathlib import Path
from typing import Dict

from kedro.framework.hooks import hook_impl
from kedro.pipeline import Pipeline

from ndc_embeddings.pipeline_factory import discover_pipelines


class PipelineFactoryHooks:
    """Hooks for automatically registering pipelines from configuration."""
    
    @hook_impl
    def register_pipelines(self) -> Dict[str, Pipeline]:
        """
        Register all pipelines defined in configuration files.
        
        This hook is called by Kedro during startup to discover and register
        all available pipelines. It reads pipeline configurations from
        conf/base/pipelines/ and creates Pipeline instances dynamically.
        
        Returns:
            Dictionary mapping pipeline names to Pipeline instances
        """
        # Get the configuration path
        conf_path = Path.cwd() / "conf"
        
        # Discover and load all pipelines
        pipelines = discover_pipelines(conf_path)
        
        # Add a default __default__ pipeline that combines all pipelines
        if pipelines:
            all_pipelines = []
            for pipeline in pipelines.values():
                all_pipelines.append(pipeline)
            
            # Combine all pipelines into a default pipeline
            combined = Pipeline(all_pipelines)
            pipelines["__default__"] = combined
        
        return pipelines

