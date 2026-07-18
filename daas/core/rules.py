import random
from typing import Any, Dict, Optional
from faker import Faker
from daas.core.logger import DaaSLogger

logger = DaaSLogger.get(__name__)

class RuleEngine:
    def __init__(self, rules_dict: Optional[Dict[str, Any]] = None):
        """
        rules_dict structure:
        {
          "rules": {
            "path.to.field": { "type": "range", "min": 1, "max": 10 },
            "path.to.array[]": { "type": "choices", "choices": ["A", "B"] }
          }
        }
        """
        self.rules = (rules_dict or {}).get("rules", {})
        self.fake = Faker()
        logger.info("RuleEngine initialized with %d custom rule(s).", len(self.rules))

    def get_rule(self, path: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve rule for a given dot-path (e.g. 'users[].age').
        """
        path = path.lstrip('.')
        logger.debug("Looking up rule for path '%s'", path)
        
        if path in self.rules:
            logger.debug("Direct match found for path '%s'", path)
            return self.rules[path]
        
        # Try stripping '[]' from the requested path to see if it matches a key in rules
        stripped_path = path.replace("[]", "")
        if stripped_path in self.rules:
            logger.debug("Fallback match found: '%s' matched rule '%s'", path, stripped_path)
            return self.rules[stripped_path]
            
        logger.debug("No rule matches path '%s'", path)
        return None

    def evaluate(self, rule: Dict[str, Any], default_value: Any = None) -> Any:
        """
        Evaluate a single rule definition to produce a value.
        """
        rule_type = rule.get("type")
        logger.debug("Evaluating rule of type: %s", rule_type)
        
        if not rule_type:
            logger.warning("Rule definition is missing 'type' key. Returning template default: %s", default_value)
            return default_value

        if rule_type == "range":
            min_val = rule.get("min")
            max_val = rule.get("max")
            if min_val is None or max_val is None:
                err_msg = "Range rule requires both 'min' and 'max' values."
                logger.error(err_msg)
                raise ValueError(err_msg)
            
            if isinstance(min_val, float) or isinstance(max_val, float):
                val = random.uniform(float(min_val), float(max_val))
                logger.debug("Range rule (float) evaluated to: %s (min=%s, max=%s)", val, min_val, max_val)
                return val
            else:
                val = random.randint(int(min_val), int(max_val))
                logger.debug("Range rule (int) evaluated to: %s (min=%s, max=%s)", val, min_val, max_val)
                return val

        elif rule_type == "choices":
            choices = rule.get("choices")
            if not choices or not isinstance(choices, list):
                err_msg = "Choices rule requires a non-empty list 'choices'."
                logger.error(err_msg)
                raise ValueError(err_msg)
            val = random.choice(choices)
            logger.debug("Choices rule evaluated to: %s (choices=%s)", val, choices)
            return val

        elif rule_type == "faker":
            provider = rule.get("provider")
            if not provider:
                err_msg = "Faker rule requires a 'provider' name."
                logger.error(err_msg)
                raise ValueError(err_msg)
            
            if not hasattr(self.fake, provider):
                err_msg = f"Faker does not support provider: '{provider}'"
                logger.error(err_msg)
                raise ValueError(err_msg)
            
            args = rule.get("args", [])
            kwargs = rule.get("kwargs", {})
            provider_method = getattr(self.fake, provider)
            val = provider_method(*args, **kwargs)
            logger.debug("Faker rule (provider='%s') evaluated to: %s", provider, val)
            return val

        elif rule_type in ("constant", "value"):
            val = rule.get("value")
            logger.debug("Constant rule evaluated to: %s", val)
            return val

        else:
            err_msg = f"Unknown rule type: '{rule_type}'"
            logger.error(err_msg)
            raise ValueError(err_msg)
