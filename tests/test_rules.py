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
