import pytest
from daas.core.registry import FormatterRegistry
from daas.core.rules import RuleEngine
from daas.core.generator import TemplateGenerator

def test_xml_formatter_registration():
    formatter_cls = FormatterRegistry.get("xml")
    assert formatter_cls is not None

def test_xml_serialization_deserialization():
    xml_data = b"""<?xml version="1.0" encoding="utf-8"?>
<user>
    <id>123</id>
    <name>Jane Doe</name>
</user>"""
    formatter = FormatterRegistry.get("xml")()
    
    # Test deserialize: root element "user" is unwrapped
    parsed = formatter.deserialize(xml_data)
    assert parsed == {"id": "123", "name": "Jane Doe"}
    
    # Test serialize: wraps it back with "user"
    serialized = formatter.serialize(parsed)
    assert b"<user>" in serialized
    assert b"<id>123</id>" in serialized
    assert b"<name>Jane Doe</name>" in serialized

def test_xml_generation_end_to_end():
    xml_data = b"""<?xml version="1.0" encoding="utf-8"?>
<user>
    <id>1</id>
    <name>Jane Doe</name>
</user>"""
    # Now rules are format-agnostic, matching standard JSON paths ("id", "name" instead of "user.id", "user.name")
    rules = {
        "rules": {
            "id": {
                "type": "range",
                "min": 1000,
                "max": 2000
            },
            "name": {
                "type": "constant",
                "value": "Modified Name"
            }
        }
    }
    
    formatter = FormatterRegistry.get("xml")()
    template_dict = formatter.deserialize(xml_data)
    assert template_dict == {"id": "1", "name": "Jane Doe"}
    
    rule_engine = RuleEngine(rules)
    generator = TemplateGenerator(rule_engine)
    
    generated_dict = generator.generate(template_dict)
    
    user_id = int(generated_dict["id"])
    assert 1000 <= user_id <= 2000
    assert generated_dict["name"] == "Modified Name"
    
    serialized_xml = formatter.serialize(generated_dict)
    assert b"<user>" in serialized_xml
    assert b"<id>" in serialized_xml
    assert b"<name>Modified Name</name>" in serialized_xml

def test_xml_formatter_errors():
    import pytest
    formatter = FormatterRegistry.get("xml")()
    # 1. Deserialize invalid XML
    with pytest.raises(Exception):
        formatter.deserialize(b"<invalid_xml_data")
        
    # 2. Serialize invalid dict structure
    with pytest.raises(Exception):
        formatter.serialize({None: "invalid"})

def test_xml_formatter_wrapped_and_multiroot():
    from unittest.mock import patch
    formatter = FormatterRegistry.get("xml")()
    formatter.root_tag = "user"
    
    # Already wrapped
    serialized = formatter.serialize({"user": {"id": "1"}})
    assert b"<user>" in serialized

    # List of elements serialization
    serialized_list = formatter.serialize([{"id": "1"}, {"id": "2"}])
    assert b"<users>" in serialized_list
    assert b"<user>" in serialized_list

    # Fallback to records if root_tag is root
    formatter.root_tag = "root"
    serialized_fallback = formatter.serialize([{"id": "1"}])
    assert b"<records>" in serialized_fallback
    assert b"<root>" in serialized_fallback
    
    # Multiroot XML parse mock (returns dict with multiple keys, triggering no-unwrapping fallback)
    formatter.root_tag = "user"
    with patch("xmltodict.parse", return_value={"root1": 1, "root2": 2}):
        res = formatter.deserialize(b"<xml></xml>")
        assert res == {"root1": 1, "root2": 2}
