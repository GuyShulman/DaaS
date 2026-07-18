from daas.core.rules import RuleEngine
from daas.core.generator import TemplateGenerator

def test_generator_simple():
    engine = RuleEngine({
        "rules": {
            "id": {"type": "range", "min": 100, "max": 200},
            "name": {"type": "constant", "value": "test_name"},
            "profile.score": {"type": "range", "min": 9.0, "max": 10.0},
            "tags[]": {"type": "choices", "choices": ["qa", "dev"]}
        }
    })
    generator = TemplateGenerator(engine)
    
    template = {
        "id": 1,
        "name": "default",
        "profile": {
            "score": 5.0,
            "active": True
        },
        "tags": ["temp"]
    }
    
    res = generator.generate(template)
    
    # Specified fields should be changed according to rules
    assert 100 <= res["id"] <= 200
    assert res["name"] == "test_name"
    assert 9.0 <= res["profile"]["score"] <= 10.0
    assert len(res["tags"]) == 1
    assert res["tags"][0] in ["qa", "dev"]
    
    # Unspecified fields should stay exactly as they were in the template
    assert res["profile"]["active"] is True
