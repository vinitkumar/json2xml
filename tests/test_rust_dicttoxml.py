"""
Tests for the Rust (PyO3) dicttoxml implementation.

These tests verify that the Rust implementation produces correct output
and matches the Python implementation for supported features.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

# Check if Rust extension is available
try:
    from json2xml_rs import (
        dicttoxml as rust_dicttoxml,  # type: ignore[import-not-found]
    )
    from json2xml_rs import (  # type: ignore[import-not-found]
        escape_xml_py,
        wrap_cdata_py,
    )

    RUST_AVAILABLE = True
except ImportError:
    RUST_AVAILABLE = False

import json2xml.dicttoxml_fast as fast_module
from json2xml import dicttoxml as py_dicttoxml
from json2xml.backend_selector import rust_renders_identically
from json2xml.dicttoxml import SerializerConfig, default_item_func

_RustBackendAdapter = fast_module._RustBackendAdapter
get_backend = fast_module.get_backend
is_rust_available = fast_module.is_rust_available
fast_dicttoxml = fast_module.dicttoxml
fast_escape_xml = fast_module.escape_xml
fast_wrap_cdata = fast_module.wrap_cdata

# Skip all tests if Rust is not available
pytestmark = pytest.mark.skipif(
    not RUST_AVAILABLE, reason="Rust extension not installed"
)


class TestRustEscapeXml:
    """Test the Rust escape_xml function."""

    def test_escape_ampersand(self):
        assert escape_xml_py("foo & bar") == "foo &amp; bar"

    def test_escape_quotes(self):
        assert escape_xml_py('say "hello"') == "say &quot;hello&quot;"

    def test_escape_apostrophe(self):
        assert escape_xml_py("it's") == "it&apos;s"

    def test_escape_less_than(self):
        assert escape_xml_py("a < b") == "a &lt; b"

    def test_escape_greater_than(self):
        assert escape_xml_py("a > b") == "a &gt; b"

    def test_escape_multiple(self):
        assert escape_xml_py("<foo & 'bar'>") == "&lt;foo &amp; &apos;bar&apos;&gt;"

    def test_escape_empty(self):
        assert escape_xml_py("") == ""

    def test_escape_no_special_chars(self):
        assert escape_xml_py("hello world") == "hello world"

    def test_escape_unicode(self):
        assert escape_xml_py("héllo wörld 日本語") == "héllo wörld 日本語"

    @pytest.mark.parametrize("invalid_char", ["\x00", "\x01", "\x0b", "\x1b", "\ufffe"])
    def test_escape_rejects_xml_1_0_forbidden_characters(self, invalid_char: str):
        with pytest.raises(ValueError, match="not allowed in XML 1.0"):
            escape_xml_py(f"before{invalid_char}after")


class TestRustWrapCdata:
    """Test the Rust wrap_cdata function."""

    def test_wrap_simple(self):
        assert wrap_cdata_py("hello") == "<![CDATA[hello]]>"

    def test_wrap_with_special_chars(self):
        # CDATA doesn't need escaping for most chars
        assert wrap_cdata_py("<foo & bar>") == "<![CDATA[<foo & bar>]]>"

    def test_wrap_with_cdata_end(self):
        # ]]> must be escaped within CDATA
        assert wrap_cdata_py("test]]>end") == "<![CDATA[test]]]]><![CDATA[>end]]>"

    def test_wrap_empty(self):
        assert wrap_cdata_py("") == "<![CDATA[]]>"

    def test_wrap_rejects_xml_1_0_forbidden_characters(self):
        with pytest.raises(ValueError, match="not allowed in XML 1.0"):
            wrap_cdata_py("before\x1bafter")


class TestRustDicttoxml:
    """Test the main Rust dicttoxml function."""

    def test_simple_dict(self):
        data = {"name": "John", "age": 30}
        result = rust_dicttoxml(data)
        assert b'<?xml version="1.0" encoding="UTF-8" ?>' in result
        assert b"<root>" in result
        assert b"</root>" in result
        assert b"<name" in result
        assert b">John</name>" in result
        assert b"<age" in result
        assert b">30</age>" in result

    def test_string_value(self):
        data = {"message": "Hello World"}
        result = rust_dicttoxml(data)
        assert b">Hello World</message>" in result
        assert b'type="str"' in result

    @pytest.mark.parametrize("cdata", [False, True])
    def test_string_value_rejects_xml_1_0_forbidden_characters(self, cdata: bool):
        with pytest.raises(ValueError, match="not allowed in XML 1.0"):
            rust_dicttoxml({"message": "before\x01after"}, cdata=cdata)

    def test_integer_value(self):
        data = {"count": 42}
        result = rust_dicttoxml(data)
        assert b">42</count>" in result
        assert b'type="int"' in result

    # @lat: [[tests#Conversion behavior#Rust backend parity#Direct key conversion]]
    def test_non_exact_string_keys_still_use_str(self):
        class Key(str):
            def __str__(self) -> str:
                return "converted"

        data = {Key("original"): 1, 2: 3}
        assert rust_dicttoxml(data, root=False, attr_type=False) == (
            b"<converted>1</converted><n2>3</n2>"
        )

    def test_float_value(self):
        data = {"price": 19.99}
        result = rust_dicttoxml(data)
        assert b">19.99</price>" in result
        assert b'type="float"' in result

    def test_boolean_true(self):
        data = {"active": True}
        result = rust_dicttoxml(data)
        assert b">true</active>" in result
        assert b'type="bool"' in result

    def test_boolean_false(self):
        data = {"active": False}
        result = rust_dicttoxml(data)
        assert b">false</active>" in result
        assert b'type="bool"' in result

    def test_none_value(self):
        data = {"empty": None}
        result = rust_dicttoxml(data)
        assert b"<empty" in result
        assert b'type="null"' in result

    def test_nested_dict(self):
        data = {"person": {"name": "John", "age": 30}}
        result = rust_dicttoxml(data)
        assert b"<person" in result
        assert b"</person>" in result
        assert b"<name" in result
        assert b"<age" in result

    def test_simple_list(self):
        data = {"numbers": [1, 2, 3]}
        result = rust_dicttoxml(data)
        assert b"<numbers" in result
        assert b"<item" in result
        assert b">1</item>" in result
        assert b">2</item>" in result
        assert b">3</item>" in result

    def test_list_of_dicts(self):
        data = {"users": [{"name": "Alice"}, {"name": "Bob"}]}
        result = rust_dicttoxml(data)
        assert b"<users" in result
        assert b">Alice</name>" in result
        assert b">Bob</name>" in result

    def test_deeply_nested(self):
        data = {"level1": {"level2": {"level3": {"value": "deep"}}}}
        result = rust_dicttoxml(data)
        assert b"<level1" in result
        assert b"<level2" in result
        assert b"<level3" in result
        assert b">deep</value>" in result

    def test_mixed_types_in_dict(self):
        data = {
            "string": "hello",
            "integer": 42,
            "float": 3.14,
            "boolean": True,
            "null": None,
            "list": [1, 2],
            "dict": {"nested": "value"},
        }
        result = rust_dicttoxml(data)
        assert b">hello</string>" in result
        assert b">42</integer>" in result
        assert b">3.14</float>" in result
        assert b">true</boolean>" in result
        assert b'type="null"' in result
        assert b"<nested" in result

    def test_special_characters_escaped(self):
        data = {"message": "Hello <World> & 'Friends'"}
        result = rust_dicttoxml(data)
        assert b"&lt;World&gt;" in result
        assert b"&amp;" in result
        assert b"&apos;Friends&apos;" in result

    def test_empty_dict(self):
        data = {}
        result = rust_dicttoxml(data)
        assert b"<root></root>" in result

    def test_empty_list(self):
        data = {"items": []}
        result = rust_dicttoxml(data)
        assert b"<items" in result


class TestRustDicttoxmlOptions:
    """Test Rust dicttoxml with various options."""

    def test_no_root(self):
        data = {"name": "John"}
        result = rust_dicttoxml(data, root=False)
        assert b"<?xml version" not in result
        assert b"<root>" not in result
        assert b"<name" in result

    def test_custom_root(self):
        data = {"name": "John"}
        result = rust_dicttoxml(data, custom_root="person")
        assert b"<person>" in result
        assert b"</person>" in result

    def test_no_attr_type(self):
        data = {"name": "John", "age": 30}
        result = rust_dicttoxml(data, attr_type=False)
        assert b'type="str"' not in result
        assert b'type="int"' not in result

    def test_with_cdata(self):
        data = {"message": "Hello <World>"}
        result = rust_dicttoxml(data, cdata=True)
        assert b"<![CDATA[Hello <World>]]>" in result

    def test_item_wrap_false(self):
        data = {"colors": ["red", "green", "blue"]}
        result = rust_dicttoxml(data, item_wrap=False)
        # Without item_wrap, items use parent tag name
        assert b"<colors" in result
        assert b">red</colors>" in result
        assert b">green</colors>" in result
        assert b">blue</colors>" in result

    def test_list_headers(self):
        data = {"colors": ["red", "green"]}
        result = rust_dicttoxml(data, list_headers=True)
        assert b'<item type="str">red</item>' in result
        assert b'<item type="str">green</item>' in result


class TestRustVsPythonCompatibility:
    """Test that Rust output matches Python for supported features."""

    def compare_outputs(self, data, **kwargs):
        """Compare Rust and Python outputs for the same input."""
        rust_result = rust_dicttoxml(data, **kwargs)
        python_result = py_dicttoxml.dicttoxml(data, **kwargs)
        return rust_result, python_result

    def test_simple_dict_matches(self):
        data = {"name": "John", "age": 30}
        rust, python = self.compare_outputs(data)
        assert rust == python

    # @lat: [[tests#Conversion behavior#Rust backend parity#Signed integer boundaries]]
    @pytest.mark.parametrize("cdata", [False, True])
    def test_integer_boundaries_match(self, cdata: bool):
        data = [-(2**63) - 1, -(2**63), -1, 0, 2**63 - 1, 2**63]
        rust, python = self.compare_outputs(data, cdata=cdata)
        assert rust == python

    def test_nested_dict_matches(self):
        data = {"person": {"name": "John", "city": "NYC"}}
        rust, python = self.compare_outputs(data)
        assert rust == python

    def test_list_matches(self):
        data = {"numbers": [1, 2, 3]}
        rust, python = self.compare_outputs(data)
        assert rust == python

    def test_bool_matches(self):
        data = {"active": True, "deleted": False}
        rust, python = self.compare_outputs(data)
        assert rust == python

    def test_none_matches(self):
        data = {"empty": None}
        rust, python = self.compare_outputs(data)
        assert rust == python

    def test_special_chars_matches(self):
        data = {"text": "Hello <World> & 'Friends'"}
        rust, python = self.compare_outputs(data)
        assert rust == python

    def test_no_root_matches(self):
        data = {"key": "value"}
        rust, python = self.compare_outputs(data, root=False)
        assert rust == python

    def test_custom_root_matches(self):
        data = {"key": "value"}
        rust, python = self.compare_outputs(data, custom_root="custom")
        assert rust == python

    def test_no_attr_type_matches(self):
        data = {"name": "John", "age": 30}
        rust, python = self.compare_outputs(data, attr_type=False)
        assert rust == python

    def test_cdata_matches(self):
        data = {"message": "Hello World"}
        rust, python = self.compare_outputs(data, cdata=True)
        assert rust == python

    def test_complex_nested_matches(self):
        data = {
            "users": [
                {"name": "Alice", "scores": [90, 85, 88]},
                {"name": "Bob", "scores": [75, 80, 82]},
            ],
            "metadata": {"count": 2, "active": True},
        }
        rust, python = self.compare_outputs(data)
        assert rust == python

    def test_item_wrap_false_matches(self):
        """Test that item_wrap=False produces matching output."""
        data = {"colors": ["red", "green", "blue"]}
        rust, python = self.compare_outputs(data, item_wrap=False)
        assert rust == python

    def test_list_headers_true_matches(self):
        """Test that list_headers=True produces matching output."""
        data = {"items": ["one", "two", "three"]}
        rust, python = self.compare_outputs(data, list_headers=True)
        assert rust == python

    def test_item_wrap_false_with_nested_dict_matches(self):
        """Test item_wrap=False with nested dicts in list."""
        data = {"users": [{"name": "Alice"}, {"name": "Bob"}]}
        rust, python = self.compare_outputs(data, item_wrap=False)
        assert rust == python

    def test_list_headers_with_nested_matches(self):
        """Test list_headers=True with nested structures."""
        data = {"products": [{"id": 1, "name": "Widget"}, {"id": 2, "name": "Gadget"}]}
        rust, python = self.compare_outputs(data, list_headers=True)
        assert rust == python

    def test_very_large_integer_matches(self):
        """Test that very large integers (beyond i64) produce matching output."""
        big_int = 10**30  # Way beyond i64 range
        data = {"huge": big_int}
        rust, python = self.compare_outputs(data)
        assert rust == python

    # @lat: [[tests#Conversion behavior#Rust and Python XML name parity]]
    @pytest.mark.parametrize(
        "data",
        [
            {"123": "value"},
            {"my key": "value"},
            {"a&b": "value"},
            {"a<b": "value"},
            {'quote"key': "value"},
            {"apost'key": "value"},
            {"-bad": "value"},
        ],
    )
    def test_xml_name_normalization_matches(self, data: dict[str, str]):
        """Test Rust and Python agree on supported XML name normalization cases."""
        rust, python = self.compare_outputs(data, root=False, attr_type=False)
        assert rust == python

    # @lat: [[tests#Conversion behavior#Parser-backed names stay on Python]]
    @pytest.mark.parametrize(
        "data",
        [
            {"ns1:node1": "value"},
            {"名前": "太郎"},
            {"": "value"},
            {"trailing ": "value"},
        ],
    )
    def test_parser_backed_names_are_not_routed_to_rust(
        self, data: dict[str, str]
    ) -> None:
        """Names whose element name Python derives from a parser stay on Python.

        The native backend reproduces only the ASCII fast path, so the selector must keep
        these payloads on the Python serializer rather than let the two disagree.
        """
        assert not rust_renders_identically(data)

        request = _request(data, root=False, attr_type=False)
        assert not _RustBackendAdapter().can_handle(request)
        assert fast_dicttoxml(
            data, root=False, attr_type=False
        ) == py_dicttoxml.dicttoxml(data, root=False, attr_type=False)


def _request(
    obj: object,
    *,
    root: bool = True,
    custom_root: str = "root",
    attr_type: bool = True,
    item_wrap: bool = True,
    cdata: bool = False,
    list_headers: bool = False,
) -> SerializerConfig:
    """Build a SerializerConfig with the defaults the public wrapper would use."""
    return SerializerConfig(
        obj=obj,
        root=root,
        custom_root=custom_root,
        ids=None,
        attr_type=attr_type,
        item_wrap=item_wrap,
        item_func=default_item_func,
        cdata=cdata,
        xml_namespaces=None,
        list_headers=list_headers,
        xpath_format=False,
        max_output_bytes=None,
        indent=None,
    )


class TestFastDicttoxmlWrapper:
    """Test the dicttoxml_fast wrapper module."""

    def test_rust_available(self):
        assert is_rust_available() is True

    def test_backend_is_rust(self):
        assert get_backend() == "rust"

    def test_basic_conversion(self):
        data = {"name": "John"}
        result = fast_dicttoxml(data)
        assert b"<name" in result
        assert b">John</name>" in result

    def test_falls_back_for_xpath_format(self):
        """xpath_format requires Python fallback."""
        data = {"name": "John"}
        result = fast_dicttoxml(data, xpath_format=True)
        # Should still work (uses Python)
        assert b"<string" in result  # XPath format uses <string> tags

    def test_falls_back_for_namespaces(self):
        """xml_namespaces requires Python fallback."""
        data = {"name": "John"}
        result = fast_dicttoxml(data, xml_namespaces={"ns": "http://example.com"})
        assert b'xmlns:ns="http://example.com"' in result

    def test_falls_back_for_item_func(self):
        """Custom item_func requires Python fallback."""
        data = {"items": [1, 2, 3]}
        result = fast_dicttoxml(data, item_func=lambda p: "element")
        assert b"<element" in result

    def test_falls_back_for_special_keys(self):
        """@attrs and other special keys require Python fallback."""
        data = {"key": {"@attrs": {"id": "123"}, "@val": "value"}}
        result = fast_dicttoxml(data)
        assert b'id="123"' in result


class TestRustEdgeCases:
    """Test edge cases and potential problem areas."""

    def test_unicode_keys(self):
        data = {"名前": "太郎", "ciudad": "México"}
        result = rust_dicttoxml(data)
        result_str = result.decode("utf-8")
        assert "太郎" in result_str
        assert "México" in result_str

    def test_numeric_string_key(self):
        # Keys that are purely numeric should be prefixed with 'n'
        data = {"123": "value"}
        result = rust_dicttoxml(data)
        # Numeric keys are always prefixed with 'n' per make_valid_xml_name
        assert b"<n123" in result

    def test_key_with_spaces(self):
        data = {"my key": "value"}
        result = rust_dicttoxml(data)
        # Spaces should be converted to underscores
        assert b"<my_key" in result or b'name="my key"' in result

    def test_large_integer(self):
        data = {"big": 9999999999999999}
        result = rust_dicttoxml(data)
        assert b"9999999999999999" in result

    def test_very_large_integer_beyond_i64(self):
        """Test integers larger than i64 max (2^63-1) are handled gracefully."""
        big_int = 10**30  # Way beyond i64 range
        data = {"huge": big_int}
        result = rust_dicttoxml(data)
        assert str(big_int).encode() in result

    def test_negative_number(self):
        data = {"negative": -42}
        result = rust_dicttoxml(data)
        assert b">-42</negative>" in result

    def test_float_precision(self):
        data = {"pi": 3.141592653589793}
        result = rust_dicttoxml(data)
        assert b"3.14159" in result  # At least 6 digits

    def test_empty_string(self):
        data = {"empty": ""}
        result = rust_dicttoxml(data)
        assert b"<empty" in result
        assert b"></empty>" in result

    def test_list_of_lists(self):
        data = {"matrix": [[1, 2], [3, 4]]}
        result = rust_dicttoxml(data)
        assert b"<matrix" in result
        assert b">1<" in result
        assert b">4<" in result

    def test_list_with_none(self):
        data = {"items": [1, None, 3]}
        result = rust_dicttoxml(data)
        assert b">1<" in result
        assert b">3<" in result
        assert b'type="null"' in result

    def test_mixed_list(self):
        data = {"mixed": ["string", 42, True, None]}
        result = rust_dicttoxml(data)
        assert b">string<" in result
        assert b">42<" in result
        assert b">true<" in result


class TestRustPerformanceBasics:
    """Basic sanity checks for performance-related behavior."""

    def test_large_dict(self):
        """Ensure large dicts don't crash."""
        data = {f"key_{i}": f"value_{i}" for i in range(1000)}
        result = rust_dicttoxml(data)
        assert b"<root>" in result
        assert b"key_999" in result

    def test_large_list(self):
        """Ensure large lists don't crash."""
        data = {"items": list(range(1000))}
        result = rust_dicttoxml(data)
        assert b"<items" in result
        assert b">999<" in result

    def test_deeply_nested_structure(self):
        """Ensure deep nesting doesn't crash."""
        data: dict[str, Any] = {"level": None}
        current: dict[str, Any] = data
        for i in range(50):
            current["level"] = {"value": i}
            current = current["level"]
        result = rust_dicttoxml(data)
        assert b"<level" in result


class TestFastDicttoxmlHelpers:
    """Test helper functions in dicttoxml_fast module."""

    def test_escape_xml_via_rust(self):
        """Test escape_xml uses Rust backend when available."""
        result = fast_escape_xml("Hello <World> & 'Friends'")
        assert "&lt;" in result
        assert "&gt;" in result
        assert "&amp;" in result
        assert "&apos;" in result

    def test_escape_xml_empty_string(self):
        """Test escape_xml with empty string."""
        result = fast_escape_xml("")
        assert result == ""

    def test_escape_xml_no_special_chars(self):
        """Test escape_xml with no special characters."""
        result = fast_escape_xml("Hello World")
        assert result == "Hello World"

    def test_wrap_cdata_via_rust(self):
        """Test wrap_cdata uses Rust backend when available."""
        result = fast_wrap_cdata("Hello <World>")
        assert result == "<![CDATA[Hello <World>]]>"

    def test_wrap_cdata_empty_string(self):
        """Test wrap_cdata with empty string."""
        result = fast_wrap_cdata("")
        assert result == "<![CDATA[]]>"

    def test_wrap_cdata_with_cdata_end_sequence(self):
        """Test wrap_cdata handles ]]> in content."""
        result = fast_wrap_cdata("Content with ]]> inside")
        assert "]]>" in result
        assert result.startswith("<![CDATA[")

    def test_special_keys_in_nested_list(self):
        """Test that special keys in lists trigger Python fallback."""
        # List containing dicts with special keys
        data = {"items": [{"@attrs": {"id": "1"}, "@val": "value"}]}
        result = fast_dicttoxml(data)
        # Should use Python fallback and handle @attrs correctly
        assert b'id="1"' in result

    def test_special_keys_deep_in_list(self):
        """Test special keys detection in deeply nested list structures."""
        data = {
            "outer": [
                {"normal": "value"},
                {"nested": {"@attrs": {"class": "test"}, "@val": "content"}},
            ]
        }
        result = fast_dicttoxml(data)
        assert b'class="test"' in result

    def test_list_with_flat_key(self):
        """Test @flat key handling in lists."""
        data = {"items": [{"name@flat": "John"}]}
        result = fast_dicttoxml(data)
        # Should use Python fallback for @flat handling
        assert b"John" in result


class TestRustRejectsUnsupportedTypes:
    """The native writer raises instead of guessing for types outside the gate."""

    # @lat: [[tests#Conversion behavior#Rust backend parity#Native writer rejects unsupported types]]
    @pytest.mark.parametrize("value", [(1, 2), {1, 2}, object(), iter([1])])
    def test_direct_call_raises_type_error(self, value: Any) -> None:
        with pytest.raises(TypeError, match="Unsupported data type"):
            rust_dicttoxml({"a": value})

    def test_selector_keeps_such_payloads_on_python(self) -> None:
        assert b">1</a>" in fast_dicttoxml({"a": Decimal("1")}, root=False)


class TestFastHelpersWithRealExtension:
    """The installed extension must not narrow the helpers' accepted inputs."""

    def test_escape_xml_accepts_numbers(self) -> None:
        assert fast_module.escape_xml(5) == "5"
        assert fast_module.escape_xml(1.5) == "1.5"

    def test_wrap_cdata_accepts_numbers(self) -> None:
        assert fast_module.wrap_cdata(5) == "<![CDATA[5]]>"


class TestFastDicttoxmlPythonFallback:
    """Test Python fallback paths in dicttoxml_fast module."""

    def test_escape_xml_python_fallback(self):
        """Test escape_xml falls back to Python when Rust unavailable."""
        from unittest.mock import patch

        with patch.object(fast_module, "_RUST", None):
            result = fast_module.escape_xml("Hello <World>")
            assert "&lt;" in result
            assert "&gt;" in result

    def test_wrap_cdata_python_fallback(self):
        """Test wrap_cdata falls back to Python when Rust unavailable."""
        from unittest.mock import patch

        with patch.object(fast_module, "_RUST", None):
            result = fast_module.wrap_cdata("Hello World")
            assert result == "<![CDATA[Hello World]]>"
