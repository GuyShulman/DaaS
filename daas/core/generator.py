import random
from typing import Any, Dict, List, Optional
from daas.core.rules import RuleEngine
from daas.core.logger import DaaSLogger

logger = DaaSLogger.get(__name__)

class TemplateGenerator:
    def __init__(self, rule_engine: RuleEngine):
        self.rule_engine = rule_engine
        logger.debug("TemplateGenerator initialized.")

    def generate(self, template: Any, path: str = "") -> Any:
        """
        Recursively traverse the template and apply generation rules.
        Fields without rules are left exactly as they are in the template.
        """
        if not path:
            logger.info("Starting template traversal for generation.")

        # 1. Check if there is an explicit rule for the current path that generates a value
        rule = self.rule_engine.get_rule(path)
        if rule is not None and "type" in rule:
            logger.debug("Rule found for path '%s': %s", path or "<root>", rule)
            val = self.rule_engine.evaluate(rule, default_value=template)
            logger.debug("Evaluated rule for path '%s' -> %s", path or "<root>", val)
            return val

        # 2. If it's a dictionary, recurse into its keys
        if isinstance(template, dict):
            logger.debug("Traversing dictionary at path '%s'", path or "<root>")
            new_dict = {}
            for k, v in template.items():
                next_path = f"{path}.{k}" if path else k
                new_dict[k] = self.generate(v, next_path)
            return new_dict

        # 3. If it's a list/array, recurse into its items
        elif isinstance(template, list):
            if not template:
                logger.debug("Empty list at path '%s', returning empty list.", path or "<root>")
                return []
            
            # Determine the length of the generated array
            length = len(template)
            array_rule = self.rule_engine.get_rule(path)
            if array_rule:
                if "length" in array_rule:
                    length = array_rule["length"]
                elif "min_items" in array_rule and "max_items" in array_rule:
                    length = random.randint(array_rule["min_items"], array_rule["max_items"])
            
            logger.debug("Traversing list at path '%s', length to generate: %d", path or "<root>", length)
            
            # Use the first element of the template as the model structure for list items
            elem_template = template[0]
            new_list = []
            for idx in range(length):
                # The path for elements inside lists will append '[]'
                new_list.append(self.generate(elem_template, f"{path}[]"))
            return new_list

        # 4. If it's a primitive and there's no rule, keep it as-is
        else:
            logger.debug("No rule specified for path '%s'. Keeping value as-is: %s", path or "<root>", template)
            return template
