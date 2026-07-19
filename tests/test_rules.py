import pytest
from daas.core.rules import RuleEngine

def test_rule_engine_range():
    engine = RuleEngine({
        "rules": {
            "age": {"type": "range", "min": 10, "max": 20},
            "score": {"type": "range", "min": 0.5, "max": 1.5}
        }
    })
    rule_age = engine.get_rule("age")
    assert rule_age is not None
    val_age = engine.evaluate(rule_age)
    assert 10 <= val_age <= 20
    assert isinstance(val_age, int)

    rule_score = engine.get_rule("score")
    assert rule_score is not None
    val_score = engine.evaluate(rule_score)
    assert 0.5 <= val_score <= 1.5
    assert isinstance(val_score, float)

def test_rule_engine_choices():
    engine = RuleEngine({
        "rules": {
            "status": {"type": "choices", "choices": ["active", "inactive"]}
        }
    })
    rule = engine.get_rule("status")
    assert rule is not None
    val = engine.evaluate(rule)
    assert val in ["active", "inactive"]

def test_rule_engine_faker():
    engine = RuleEngine({
        "rules": {
            "email": {"type": "faker", "provider": "email"}
        }
    })
    rule = engine.get_rule("email")
    assert rule is not None
    val = engine.evaluate(rule)
    assert "@" in val

def test_rule_engine_constant():
    engine = RuleEngine({
        "rules": {
            "fixed": {"type": "constant", "value": "hello"}
        }
    })
    rule = engine.get_rule("fixed")
    assert rule is not None
    val = engine.evaluate(rule)
    assert val == "hello"

def test_rule_engine_invalid_configurations():
    # 1. Invalid rule type
    with pytest.raises(ValueError, match="Unknown rule type"):
        engine = RuleEngine({"rules": {"bad_field": {"type": "unknown_type"}}})
        rule = engine.get_rule("bad_field")
        engine.evaluate(rule)

    # 2. Choices with empty list
    with pytest.raises(ValueError, match="Choices rule requires a non-empty list"):
        engine = RuleEngine({"rules": {"bad_field": {"type": "choices", "choices": []}}})
        rule = engine.get_rule("bad_field")
        engine.evaluate(rule)

    # 3. Faker rule with missing provider
    with pytest.raises(ValueError, match="Faker rule requires a 'provider' name"):
        engine = RuleEngine({"rules": {"bad_field": {"type": "faker"}}})
        rule = engine.get_rule("bad_field")
        engine.evaluate(rule)

    # 4. Faker rule with invalid provider
    with pytest.raises(ValueError, match="Faker does not support provider"):
        engine = RuleEngine({"rules": {"bad_field": {"type": "faker", "provider": "invalid_fake_provider"}}})
        rule = engine.get_rule("bad_field")
        engine.evaluate(rule)

def test_rule_engine_empty():
    engine = RuleEngine()
    assert engine.get_rule("any_field") is None

def test_rule_engine_additional_edge_cases():
    # 1. Stripped path fallback match ("items" key mapped to query "items[]")
    engine = RuleEngine({"rules": {"items": {"type": "constant", "value": "fallback_val"}}})
    rule = engine.get_rule("items[]")
    assert rule == {"type": "constant", "value": "fallback_val"}

    # 2. Rule evaluation with missing 'type' key
    assert engine.evaluate({"some_key": "val"}, default_value="default") == "default"

    # 3. Range rule validation error (missing max)
    with pytest.raises(ValueError, match="Range rule requires both 'min' and 'max' values"):
        engine.evaluate({"type": "range", "min": 10})


