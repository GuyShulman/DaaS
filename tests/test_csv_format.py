import pytest
from daas.core.registry import FormatterRegistry
from daas.formats.csv_format import flatten_dict, unflatten_dict

def test_csv_flatten_unflatten_helpers():
    # 1. Flattening nested dictionary
    nested = {
        "id": 1,
        "profile": {
            "age": 25,
            "score": 9.5
        }
    }
    flat = flatten_dict(nested)
    assert flat == {
        "id": 1,
        "profile.age": 25,
        "profile.score": 9.5
    }

    # 2. Unflattening dictionary
    unflat = unflatten_dict(flat)
    # Note: numbers will remain numbers because we did not serialize to strings yet
    assert unflat == nested

def test_csv_formatter_serialization():
    csv_formatter = FormatterRegistry.get("csv")()
    
    # 1. Serialize single dict
    single_data = {"id": 123, "profile": {"age": 30}}
    serialized_single = csv_formatter.serialize(single_data)
    assert b"id,profile.age" in serialized_single
    assert b"123,30" in serialized_single

    # 2. Serialize list of dicts
    list_data = [
        {"id": 123, "profile": {"age": 30}},
        {"id": 456, "profile": {"age": 35}, "extra": "val"}
    ]
    serialized_list = csv_formatter.serialize(list_data)
    assert b"id,profile.age,extra" in serialized_list
    assert b"123,30," in serialized_list
    assert b"456,35,val" in serialized_list

    # 3. Serialize empty list
    assert csv_formatter.serialize([]) == b""

    # 4. Serialize invalid data type
    with pytest.raises(TypeError):
        csv_formatter.serialize("not_a_dict_or_list")

def test_csv_formatter_deserialization():
    csv_formatter = FormatterRegistry.get("csv")()
    
    # 1. Deserialize single row CSV
    csv_single = b"id,profile.age\n123,30\n"
    res_single = csv_formatter.deserialize(csv_single)
    # Note: csv.DictReader parses everything as string
    assert res_single == {"id": "123", "profile": {"age": "30"}}

    # 2. Deserialize multi-row CSV
    csv_multi = b"id,profile.age\n123,30\n456,35\n"
    res_multi = csv_formatter.deserialize(csv_multi)
    assert isinstance(res_multi, list)
    assert len(res_multi) == 2
    assert res_multi[0] == {"id": "123", "profile": {"age": "30"}}
    assert res_multi[1] == {"id": "456", "profile": {"age": "35"}}

    # 3. Deserialize invalid string bytes (triggers error)
    with pytest.raises(Exception):
        # We can trigger dynamic decode failure using invalid surrogates or mock it
        csv_formatter.deserialize(b"\xff\xfe\x00")

def test_csv_schema_validation_unsupported():
    csv_formatter = FormatterRegistry.get("csv")()
    with pytest.raises(ValueError, match="CSV format does not support schema validation"):
        csv_formatter.validate_schema({"id": 1}, "schema.json")
