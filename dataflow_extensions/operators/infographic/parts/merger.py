from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow import get_logger
from dataflow.utils.storage import DataFlowStorage
from dataflow.core import OperatorABC


@OPERATOR_REGISTRY.register()
class InfographicPromptMerger(OperatorABC):
    """
    Infographic Prompt Merger
    
    Merges 8 separate parts into a single complete JSON object.
    """
    
    PART_KEYS = [
        "part1_config",
        "part2_visual",
        "part3_headline",
        "part4_label",
        "part5_nodes",
        "part6_interaction",
        "part7_constraints",
        "part8_rendering",
    ]
    
    OUTPUT_KEY = "generated_prompt"
    
    def __init__(self):
        self.logger = get_logger()
    
    @staticmethod
    def get_desc(lang: str = "zh"):
        if lang == "zh":
            return (
                "合并 8 个独立的信息图提示部分为一个完整的 JSON 对象。\n"
                "输入字段：part1_config, part2_visual, ..., part8_rendering\n"
                "输出字段：generated_prompt"
            )
        else:
            return (
                "Merges 8 separate infographic prompt parts into a single complete JSON object.\n"
                "Input fields: part1_config, part2_visual, ..., part8_rendering\n"
                "Output field: generated_prompt"
            )
    
    def run(self, storage: DataFlowStorage, output_key: str = None):
        """
        Merge 8 parts into a single JSON object
        
        Args:
            storage: DataFlowStorage instance
            output_key: Output field name (defaults to "generated_prompt")
        
        Returns:
            output_key: The output field name
        """
        self.output_key = output_key or self.OUTPUT_KEY
        self.logger.info(f"Running {self.__class__.__name__}...")
        
        dataframe = storage.read("dataframe")
        self.logger.info(f"Loaded {len(dataframe)} rows for merging")
        
        # Check which parts exist
        existing_parts = [k for k in self.PART_KEYS if k in dataframe.columns]
        self.logger.info(f"Found {len(existing_parts)} parts: {existing_parts}")
        
        if len(existing_parts) == 0:
            self.logger.error("No parts found to merge")
            return self.output_key
        
        # Merge parts
        merged_data = []
        valid_indices = []
        
        for index, row in dataframe.iterrows():
            merged = {}
            has_data = False
            
            for part_key in existing_parts:
                part_value = row.get(part_key)
                if part_value and isinstance(part_value, dict):
                    merged.update(part_value)
                    has_data = True
            
            if has_data:
                merged_data.append(merged)
                valid_indices.append(index)
        
        if not merged_data:
            self.logger.error("No valid data to merge")
            dataframe = dataframe.head(0)
        else:
            dataframe = dataframe.iloc[valid_indices].copy()
            dataframe[self.output_key] = merged_data
        
        storage.write(dataframe)
        self.logger.info(f"Saved {len(dataframe)} merged rows")
        
        return self.output_key
