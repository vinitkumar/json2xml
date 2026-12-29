from __future__ import annotations

import datetime
import numbers
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from functools import lru_cache
from io import BytesIO
from random import SystemRandom
from typing import Any, TypeAlias, Union, cast

__lazy_modules__ = ["defusedxml.minidom"]

# Create a safe random number generator
_SAFE_RANDOM = SystemRandom()

_XML_ESCAPE_CHARS = frozenset("&\"'<>")


class _XMLWriter:
    """Small UTF-8 byte writer used by the internal streaming serializer.

    Callers describe structure as they serialize: ``start``/``end`` for
    container tags, ``element`` for a complete one-line element, and ``write``
    for character data. Compact output has no layout, so those structural
    methods are aliases of ``write`` here and the hot path stays at one call
    per fragment. :class:`_IndentingXMLWriter` gives them meaning.
    """

    __slots__ = ("_buffer", "_max_output_bytes")

    def __init__(self, max_output_bytes: int | None = None) -> None:
        self._buffer = BytesIO()
        self._max_output_bytes = max_output_bytes

    def write(self, value: str) -> None:
        encoded = value.encode("utf-8")
        if (
            self._max_output_bytes is not None
            and self._buffer.tell() + len(encoded) > self._max_output_bytes
        ):
            raise ValueError("XML output size limit exceeded")
        self._buffer.write(encoded)

    element = write
    start = write
    end = write

    def to_bytes(self) -> bytes:
        return self._buffer.getvalue()


class _IndentingXMLWriter(_XMLWriter):
    """Lay out block structure as serialized fragments arrive.

    Indentation is decided from the calls the serializer already makes, so
    pretty output never requires a second pass over generated markup.
    """

    __slots__ = ("_indent", "_depth", "_inline")

    def __init__(self, max_output_bytes: int | None, indent: str) -> None:
        super().__init__(max_output_bytes)
        self._indent = indent
        self._depth = 0
        self._inline = False

    def write(self, value: str) -> None:
        """Write character data, which keeps the closing tag on this line."""
        super().write(value)
        if value:
            self._inline = True

    def element(self, value: str) -> None:
        """Write a complete element on its own line."""
        self._newline()
        super().write(value)

    def start(self, value: str) -> None:
        """Write an opening tag and indent up to the matching end."""
        self._newline()
        super().write(value)
        self._depth += 1
        self._inline = False

    def end(self, value: str) -> None:
        """Write the closing tag for the most recent start."""
        self._depth -= 1
        if not self._inline:
            self._newline()
        super().write(value)
        self._inline = False

    def _newline(self) -> None:
        if self._buffer.tell():
            super().write("\n")
        if self._depth:
            super().write(self._indent * self._depth)
        self._inline = False

    def to_bytes(self) -> bytes:
        if self._buffer.tell():
            super().write("\n")
        return super().to_bytes()


def _make_writer(max_output_bytes: int | None, indent: str | None) -> _XMLWriter:
    """Return the writer matching the requested output layout."""
    if indent is None:
        return _XMLWriter(max_output_bytes)
    return _IndentingXMLWriter(max_output_bytes, indent)


def make_id(element: str, start: int = 100000, end: int = 999999) -> str:
    """
    Generate a random ID for a given element.

    Args:
        element (str): The element to generate an ID for.
        start (int, optional): The lower bound for the random number. Defaults to 100000.
        end (int, optional): The upper bound for the random number. Defaults to 999999.

    Returns:
        str: The generated ID.
    """
    return f"{element}_{_SAFE_RANDOM.randint(start, end)}"


def get_unique_id(element: str) -> str:
    """
    Generate an ID for a given element.

    Args:
        element (str): The element to generate an ID for.

    Returns:
        str: The generated ID.
    """
    return make_id(element)


# Only the truthiness of ``ids`` is ever consulted, so any value is a valid argument:
# the historical list form, a bool, or an int all enable generated id attributes.
IdsOption: TypeAlias = object

ELEMENT = Union[
    str,
    int,
    float,
    bool,
    complex,
    Decimal,
    Fraction,
    numbers.Number,
    Sequence[Any],
    datetime.datetime,
    datetime.date,
    datetime.time,
    None,
    dict[str, Any],
]


def _is_number(value: Any) -> bool:
    """Recognize common numbers without paying for abstract-class dispatch."""
    value_type = type(value)
    if value_type is bool:
        return False
    if value_type is int or value_type is float or value_type is complex:
        return True
    return isinstance(value, numbers.Number)


# Serialization kinds shared by every element writer below. Keeping the type
# decision in one place means adding or changing a supported type is a single
# edit instead of four parallel ones.
_KIND_BOOL = 0
_KIND_SCALAR = 1
_KIND_NONE = 2
_KIND_DICT = 3
_KIND_SEQUENCE = 4
_KIND_DATETIME = 5
_KIND_UNSUPPORTED = 6

_EXACT_KINDS: dict[type, int] = {
    bool: _KIND_BOOL,
    str: _KIND_SCALAR,
    int: _KIND_SCALAR,
    float: _KIND_SCALAR,
    complex: _KIND_SCALAR,
    type(None): _KIND_NONE,
    dict: _KIND_DICT,
    list: _KIND_SEQUENCE,
    tuple: _KIND_SEQUENCE,
}


def _classify(value: Any) -> int:
    """Return the serialization kind for a value.

    The exact-type dict lookup keeps native JSON values off abstract dispatch,
    and the isinstance ladder below preserves the established fallback order
    for string, numeric, date-like, mapping, and sequence subclasses.
    """
    kind = _EXACT_KINDS.get(type(value))
    if kind is not None:
        return kind
    if isinstance(value, str) or _is_number(value):
        return _KIND_SCALAR
    if hasattr(value, "isoformat"):
        return _KIND_DATETIME
    if isinstance(value, dict):
        return _KIND_DICT
    if isinstance(value, Sequence):
        return _KIND_SEQUENCE
    return _KIND_UNSUPPORTED


# Type attribute values for native JSON types, keyed by exact type like _EXACT_KINDS.
_EXACT_TYPE_NAMES: dict[type, str] = {
    type(None): "null",
    str: "str",
    int: "int",
    float: "float",
    bool: "bool",
    dict: "dict",
    list: "list",
    tuple: "list",
}


def get_xml_type(val: Any) -> str:
    """
    Get the XML type of a given value.

    Args:
        val (ELEMENT): The value to get the type of.

    Returns:
        str: The XML type.
    """
    name = _EXACT_TYPE_NAMES.get(type(val))
    if name is not None:
        return name
    # Subclasses and other Number implementations take the historical fallback names.
    if isinstance(val, str):
        return "str"
    if _is_number(val):
        return "number"
    if isinstance(val, dict):
        return "dict"
    if isinstance(val, Sequence):
        return "list"
    return type(val).__name__


# @lat: [[behavior#XML output safety]]
def _validate_xml_chars(value: str) -> None:
    """Reject characters excluded from the XML 1.0 Char production."""
    # XML 1.0 character production: https://www.w3.org/TR/xml/#charsets
    # isprintable() keeps the common path in C; only strings containing a
    # non-printable character need the explicit code-point boundary checks.
    if not value or value.isprintable():
        return

    for character in value:
        codepoint = ord(character)
        is_forbidden_control = codepoint < 0x20 and codepoint not in (0x09, 0x0A, 0x0D)
        is_surrogate = 0xD800 <= codepoint <= 0xDFFF
        is_bmp_noncharacter = codepoint in (0xFFFE, 0xFFFF)
        if is_forbidden_control or is_surrogate or is_bmp_noncharacter:
            raise ValueError(f"Character U+{codepoint:04X} is not allowed in XML 1.0")


def escape_xml(s: str | int | float | numbers.Number | None) -> str:
    """
    Escape a string for use in XML.

    Args:
        s (str | numbers.Number): The string to escape.

    Returns:
        str: The escaped string.
    """
    value = s if isinstance(s, str) else str(s)
    _validate_xml_chars(value)
    if _XML_ESCAPE_CHARS.isdisjoint(value):
        return value
    value = value.replace("&", "&amp;")
    value = value.replace('"', "&quot;")
    value = value.replace("'", "&apos;")
    value = value.replace("<", "&lt;")
    return value.replace(">", "&gt;")


def make_attrstring(attr: dict[str, Any]) -> str:
    """
    Create a string of XML attributes from a dictionary.

    Args:
        attr (dict[str, Any]): The dictionary of attributes.

    Returns:
        str: The string of XML attributes.
    """
    if not attr:
        return ""
    if len(attr) == 1:
        key, val = next(iter(attr.items()))
        if key == "type":
            return f' type="{escape_xml(val)}"'
        validate_xml_attr_names(attr)
        return f' {key}="{escape_xml(val)}"'
    validate_xml_attr_names(attr)
    attrstring = " ".join(f'{k}="{escape_xml(v)}"' for k, v in attr.items())
    return f" {attrstring}"


def make_typed_attrstring(attr: dict[str, Any], xml_type: str) -> str:
    """Create XML attributes with a type value without mutating caller attrs."""
    if not attr:
        return f' type="{xml_type}"'

    typed_attr = dict(attr)
    typed_attr["type"] = xml_type
    return make_attrstring(typed_attr)


def _is_fast_valid_xml_name(key: str) -> bool:
    """Return True for ASCII XML names known to be accepted by the legacy parser."""
    if not key or not key.isascii() or ":" in key:
        return False
    first = key[0]
    if not (first.isalpha() or first == "_"):
        return False
    return all(char.isalnum() or char in {"-", "_", "."} for char in key[1:])


# Keep caller-controlled names bounded so cache churn cannot grow memory indefinitely.
@lru_cache(maxsize=4096)
def key_is_valid_xml(key: str) -> bool:
    """
    Check if a key is a valid XML name.

    Args:
        key (str): The key to check.

    Returns:
        bool: True if the key is a valid XML name, False otherwise.
    """
    key = str(key)
    if _is_fast_valid_xml_name(key):
        return True
    if not key or key.isdigit() or ":" in key:
        return False

    from defusedxml.minidom import parseString

    test_xml = f'<?xml version="1.0" encoding="UTF-8" ?><{key}>foo</{key}>'
    try:
        parseString(test_xml)
        return True
    except Exception:  # minidom does not implement exceptions well
        return False


# Keep caller-controlled names bounded so cache churn cannot grow memory indefinitely.
@lru_cache(maxsize=4096)
def key_is_valid_xml_attr(key: str) -> bool:
    """Return True when key can be emitted directly as an XML attribute name."""
    key = str(key)
    if _is_fast_valid_xml_name(key):
        return True
    if not key:
        return False

    from defusedxml.minidom import parseString

    test_xml = f'<?xml version="1.0" encoding="UTF-8" ?><root {key}="value"></root>'
    try:
        parseString(test_xml)
        return True
    except Exception:  # minidom does not implement exceptions well
        return False


def validate_xml_attr_names(attr: dict[str, Any]) -> None:
    """Reject attributes that would make the generated XML malformed."""
    for key in attr:
        if not key_is_valid_xml_attr(key):
            raise ValueError(f"Invalid XML attribute name: {key}")


def make_valid_xml_name(key: str, attr: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Return a valid XML element name and carry the original key as metadata when needed."""
    key = str(key)

    if key_is_valid_xml(key):
        return key, attr

    if key.isdigit():
        return f"n{key}", attr

    key_with_underscores = key.replace(" ", "_")
    if key_is_valid_xml(key_with_underscores):
        return key_with_underscores, attr

    if ":" in key:
        prefix, _, local = key.partition(":")
        if (
            ":" not in local
            and prefix.lower() != "xmlns"
            and not any(char.isspace() for char in key)
            and key_is_valid_xml(prefix)
            and key_is_valid_xml(local)
        ):
            return key, attr

    attr["name"] = key
    return "key", attr


def wrap_cdata(s: str | int | float | numbers.Number) -> str:
    """Wraps a string into CDATA sections"""
    value = str(s)
    _validate_xml_chars(value)
    value = value.replace("]]>", "]]]]><![CDATA[>")
    return "<![CDATA[" + value + "]]>"


def default_item_func(parent: str) -> str:
    return "item"


# XPath 3.1 json-to-xml conversion
# Spec: https://www.w3.org/TR/xpath-functions-31/#json-to-xml-mapping
XPATH_FUNCTIONS_NS = "http://www.w3.org/2005/xpath-functions"


def get_xpath31_tag_name(val: Any) -> str:
    """
    Determine XPath 3.1 tag name by Python type.

    See: https://www.w3.org/TR/xpath-functions-31/#func-json-to-xml

    Args:
        val: The value to get the tag name for.

    Returns:
        str: The XPath 3.1 tag name (map, array, string, number, boolean, null).
    """
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "boolean"
    if isinstance(val, dict):
        return "map"
    if _is_number(val):
        return "number"
    if isinstance(val, str):
        return "string"
    if isinstance(val, (bytes, bytearray)):
        return "string"
    if isinstance(val, Sequence):
        return "array"
    return "string"


# @lat: [[behavior#XPath 3.1 format]]
def convert_to_xpath31(obj: Any, parent_key: str | None = None) -> str:
    """
    Convert a Python object to XPath 3.1 json-to-xml format.

    See: https://www.w3.org/TR/xpath-functions-31/#json-to-xml-mapping

    Args:
        obj: The object to convert.
        parent_key: The key from the parent dict (used for key attribute).

    Returns:
        str: XML string in XPath 3.1 format.
    """
    output = _XMLWriter()
    _append_xpath31(output, obj, parent_key)
    return output.to_bytes().decode("utf-8")


def _append_xpath31(
    output: _XMLWriter,
    obj: Any,
    parent_key: str | None = None,
    namespace: bool = False,
) -> None:
    """Append XPath 3.1 json-to-xml output without building child strings."""
    key_attr = f' key="{escape_xml(parent_key)}"' if parent_key is not None else ""
    namespace_attr = f' xmlns="{XPATH_FUNCTIONS_NS}"' if namespace else ""
    tag_name = get_xpath31_tag_name(obj)

    if tag_name == "null":
        output.element(f"<null{namespace_attr}{key_attr}/>")
    elif tag_name == "boolean":
        output.element(
            f"<boolean{namespace_attr}{key_attr}>{str(obj).lower()}</boolean>"
        )
    elif tag_name == "number":
        output.element(f"<number{namespace_attr}{key_attr}>{obj}</number>")
    elif tag_name == "string":
        output.element(
            f"<string{namespace_attr}{key_attr}>{escape_xml(str(obj))}</string>"
        )
    elif tag_name == "map":
        output.start(f"<map{namespace_attr}{key_attr}>")
        for key, val in obj.items():
            _append_xpath31(output, val, key)
        output.end("</map>")
    elif tag_name == "array":
        output.start(f"<array{namespace_attr}{key_attr}>")
        for item in obj:
            _append_xpath31(output, item)
        output.end("</array>")
    else:
        output.element(
            f"<string{namespace_attr}{key_attr}>{escape_xml(str(obj))}</string>"
        )


def convert(
    obj: Any,
    ids: IdsOption,
    attr_type: bool,
    item_func: Callable[[str], str],
    cdata: bool,
    item_wrap: bool,
    parent: str = "root",
    list_headers: bool = False,
) -> str:
    """Routes the elements of an object to the right function to convert them
    based on their data type.

    Retained as public API for downstream callers. No code inside this
    library calls it; conversion goes through the streaming ``_append_*``
    functions, which this delegates to so behavior cannot diverge.
    """
    output = _XMLWriter()
    _append_convert(
        output,
        obj,
        ids,
        attr_type,
        item_func,
        cdata,
        item_wrap,
        parent,
        list_headers=list_headers,
    )
    return output.to_bytes().decode("utf-8")


def is_primitive_type(val: Any) -> bool:
    return val is None or isinstance(val, (str, bool)) or _is_number(val)


def dict2xml_str(
    attr_type: bool,
    attr: dict[str, Any],
    item: dict[str, Any],
    item_func: Callable[[str], str],
    cdata: bool,
    item_name: str,
    item_wrap: bool,
    parentIsList: bool,
    parent: str = "",
    list_headers: bool = False,
) -> str:
    """Convert a dict into an XML string.

    Retained as public API for downstream callers. No code inside this
    library calls it; conversion goes through the streaming ``_append_*``
    functions, which this delegates to so behavior cannot diverge.
    """
    output = _XMLWriter()
    _append_dict2xml_str(
        output,
        attr_type,
        attr,
        item,
        item_func,
        cdata,
        item_name,
        item_wrap,
        parentIsList,
        parent,
        list_headers=list_headers,
    )
    return output.to_bytes().decode("utf-8")


def list2xml_str(
    attr_type: bool,
    attr: dict[str, Any],
    item: Sequence[Any],
    item_func: Callable[[str], str],
    cdata: bool,
    item_name: str,
    item_wrap: bool,
    list_headers: bool = False,
) -> str:
    """Convert a list into an XML string.

    Retained as public API for downstream callers. No code inside this
    library calls it; conversion goes through the streaming ``_append_*``
    functions, which this delegates to so behavior cannot diverge.
    """
    output = _XMLWriter()
    _append_list2xml_str(
        output,
        attr_type,
        attr,
        item,
        item_func,
        cdata,
        item_name,
        item_wrap,
        list_headers=list_headers,
    )
    return output.to_bytes().decode("utf-8")


def convert_dict(
    obj: dict[str, Any],
    ids: IdsOption,
    parent: str,
    attr_type: bool,
    item_func: Callable[[str], str],
    cdata: bool,
    item_wrap: bool,
    list_headers: bool = False,
) -> str:
    """Converts a dict into an XML string.

    Retained as public API for downstream callers. No code inside this
    library calls it; conversion goes through the streaming ``_append_*``
    functions, which this delegates to so behavior cannot diverge.
    """
    output = _XMLWriter()
    _append_convert_dict(
        output,
        obj,
        ids,
        parent,
        attr_type,
        item_func,
        cdata,
        item_wrap,
        list_headers=list_headers,
    )
    return output.to_bytes().decode("utf-8")


def convert_list(
    items: Sequence[Any],
    ids: IdsOption,
    parent: str,
    attr_type: bool,
    item_func: Callable[[str], str],
    cdata: bool,
    item_wrap: bool,
    list_headers: bool = False,
) -> str:
    """Converts a list into an XML string.

    Retained as public API for downstream callers. No code inside this
    library calls it; conversion goes through the streaming ``_append_*``
    functions, which this delegates to so behavior cannot diverge.
    """
    output = _XMLWriter()
    _append_convert_list(
        output,
        items,
        ids,
        parent,
        attr_type,
        item_func,
        cdata,
        item_wrap,
        list_headers=list_headers,
    )
    return output.to_bytes().decode("utf-8")


def _append_convert(
    output: _XMLWriter,
    obj: Any,
    ids: IdsOption,
    attr_type: bool,
    item_func: Callable[[str], str],
    cdata: bool,
    item_wrap: bool,
    parent: str = "root",
    list_headers: bool = False,
) -> None:
    """Append converted XML directly into output without building subtree strings."""
    item_name = item_func(parent)
    kind = _classify(obj)

    if kind == _KIND_SCALAR:
        output.element(
            convert_kv(
                key=item_name, val=obj, attr_type=attr_type, attr={}, cdata=cdata
            )
        )
    elif kind == _KIND_BOOL:
        output.element(
            convert_bool(key=item_name, val=obj, attr_type=attr_type, cdata=cdata)
        )
    elif kind == _KIND_DICT:
        _append_convert_dict(
            output,
            cast("dict[str, Any]", obj),
            ids,
            parent,
            attr_type,
            item_func,
            cdata,
            item_wrap,
            list_headers=list_headers,
        )
    elif kind == _KIND_SEQUENCE:
        _append_convert_list(
            output,
            obj,
            ids,
            parent,
            attr_type,
            item_func,
            cdata,
            item_wrap,
            list_headers=list_headers,
        )
    elif kind == _KIND_NONE:
        output.element(convert_none(key=item_name, attr_type=attr_type, cdata=cdata))
    elif kind == _KIND_DATETIME:
        output.element(
            convert_kv(
                key=item_name,
                val=obj.isoformat(),
                attr_type=attr_type,
                attr={},
                cdata=cdata,
            )
        )
    else:
        raise TypeError(f"Unsupported data type: {obj} ({type(obj).__name__})")


def _append_dict2xml_str(
    output: _XMLWriter,
    attr_type: bool,
    attr: dict[str, Any],
    item: dict[str, Any],
    item_func: Callable[[str], str],
    cdata: bool,
    item_name: str,
    item_wrap: bool,
    parentIsList: bool,
    parent: str = "",
    list_headers: bool = False,
) -> None:
    """Append a dict element using the same shape as dict2xml_str."""
    ids: IdsOption = None
    attr = dict(attr)

    if attr_type:
        attr["type"] = get_xml_type(item)
    has_custom_attrs = "@attrs" in item
    if has_custom_attrs:
        raw_attrs = item["@attrs"]
        val_attr = raw_attrs if isinstance(raw_attrs, dict) else dict(raw_attrs)
        rawitem = (
            item["@val"]
            if "@val" in item
            else {key: value for key, value in item.items() if key != "@attrs"}
        )
    else:
        val_attr = attr
        rawitem = item.get("@val", item)

    if parentIsList and list_headers:
        if len(val_attr) > 0 and not item_wrap:
            output.start(f"<{parent}{make_attrstring(val_attr)}>")
        else:
            output.start(f"<{parent}>")
        _append_rawitem(
            output,
            rawitem,
            ids,
            attr_type,
            item_func,
            cdata,
            item_wrap,
            item_name,
            list_headers,
        )
        output.end(f"</{parent}>")
    elif item.get("@flat", False) or (parentIsList and not item_wrap):
        _append_rawitem(
            output,
            rawitem,
            ids,
            attr_type,
            item_func,
            cdata,
            item_wrap,
            item_name,
            list_headers,
        )
    else:
        output.start(f"<{item_name}{make_attrstring(val_attr)}>")
        _append_rawitem(
            output,
            rawitem,
            ids,
            attr_type,
            item_func,
            cdata,
            item_wrap,
            item_name,
            list_headers,
        )
        output.end(f"</{item_name}>")


def _append_rawitem(
    output: _XMLWriter,
    rawitem: Any,
    ids: IdsOption,
    attr_type: bool,
    item_func: Callable[[str], str],
    cdata: bool,
    item_wrap: bool,
    item_name: str,
    list_headers: bool,
) -> None:
    kind = _classify(rawitem)
    if kind == _KIND_NONE:
        return
    if kind == _KIND_SCALAR:
        output.write(escape_xml(str(rawitem)))
    elif kind == _KIND_BOOL:
        output.write("true" if rawitem else "false")
    else:
        # Containers, date-like values, and unsupported objects all round-trip
        # through the element writer, which raises for anything it cannot map.
        _append_convert(
            output,
            rawitem,
            ids,
            attr_type,
            item_func,
            cdata,
            item_wrap,
            item_name,
            list_headers=list_headers,
        )


def _append_list2xml_str(
    output: _XMLWriter,
    attr_type: bool,
    attr: dict[str, Any],
    item: Sequence[Any],
    item_func: Callable[[str], str],
    cdata: bool,
    item_name: str,
    item_wrap: bool,
    list_headers: bool = False,
) -> None:
    ids: IdsOption = None
    attr = dict(attr)
    if attr_type:
        attr["type"] = get_xml_type(item)
    flat = False
    if item_name.endswith("@flat"):
        item_name = item_name[0:-5]
        flat = True

    if (
        flat
        or (len(item) > 0 and is_primitive_type(item[0]) and not item_wrap)
        or list_headers
    ):
        _append_convert_list(
            output,
            item,
            ids,
            item_name,
            attr_type,
            item_func,
            cdata,
            item_wrap,
            list_headers=list_headers,
        )
        return

    output.start(f"<{item_name}{make_attrstring(attr)}>")
    _append_convert_list(
        output,
        item,
        ids,
        item_name,
        attr_type,
        item_func,
        cdata,
        item_wrap,
        list_headers=list_headers,
    )
    output.end(f"</{item_name}>")


def _append_convert_dict(
    output: _XMLWriter,
    obj: dict[str, Any],
    ids: IdsOption,
    parent: str,
    attr_type: bool,
    item_func: Callable[[str], str],
    cdata: bool,
    item_wrap: bool,
    list_headers: bool = False,
) -> None:
    """Append a dict as XML without allocating a joined child subtree."""
    for key, val in obj.items():
        kind = _classify(val)
        attr = {} if not ids else {"id": f"{get_unique_id(parent)}"}
        key_is_flat = isinstance(key, str) and key.endswith("@flat")
        xml_key = key[:-5] if key_is_flat else key

        key, attr = make_valid_xml_name(xml_key, attr)

        if kind == _KIND_SCALAR:
            output.element(
                convert_kv_valid_name(
                    key=key, val=val, attr_type=attr_type, attr=attr, cdata=cdata
                )
            )
        elif kind == _KIND_BOOL:
            output.element(convert_bool_valid_name(key, val, attr_type, attr))
        elif kind == _KIND_DICT:
            _append_dict2xml_str(
                output,
                attr_type,
                attr,
                val,
                item_func,
                cdata,
                key,
                item_wrap,
                False,
                list_headers=list_headers,
            )
        elif kind == _KIND_SEQUENCE:
            _append_list2xml_str(
                output,
                attr_type=attr_type,
                attr=attr,
                item=val,
                item_func=item_func,
                cdata=cdata,
                item_name=f"{key}@flat" if key_is_flat else key,
                item_wrap=item_wrap,
                list_headers=list_headers,
            )
        elif kind == _KIND_NONE:
            output.element(convert_none_valid_name(key, attr_type, attr))
        elif kind == _KIND_DATETIME:
            output.element(
                convert_kv_valid_name(
                    key=key,
                    val=val.isoformat(),
                    attr_type=attr_type,
                    attr=attr,
                    cdata=cdata,
                )
            )
        else:
            raise TypeError(f"Unsupported data type: {val} ({type(val).__name__})")


def _append_convert_list(
    output: _XMLWriter,
    items: Sequence[Any],
    ids: IdsOption,
    parent: str,
    attr_type: bool,
    item_func: Callable[[str], str],
    cdata: bool,
    item_wrap: bool,
    list_headers: bool = False,
) -> None:
    """Append a list as XML without allocating a joined child subtree."""
    item_name = item_func(parent)
    if item_name.endswith("@flat"):
        item_name = item_name[:-5]
    item_name, item_name_attr = make_valid_xml_name(item_name, {})
    scalar_key = item_name if item_wrap else parent
    scalar_key, scalar_key_attr = make_valid_xml_name(scalar_key, {})
    # Dict members under list_headers borrow the parent as their tag. A rootless document
    # has no parent name, so normalize it like any other element name instead of emitting
    # the empty tag "<>".
    header_key, header_key_attr = make_valid_xml_name(parent, {})
    this_id = get_unique_id(parent) if ids else None

    for i, item in enumerate(items):
        kind = _classify(item)
        attr: dict[str, Any] = {"id": f"{this_id}_{i + 1}"} if ids else {}

        if kind == _KIND_SCALAR:
            # Scalars are named for the parent when items are not wrapped.
            if scalar_key_attr:
                attr.update(scalar_key_attr)
            output.element(
                convert_kv_valid_name(
                    key=scalar_key,
                    val=item,
                    attr_type=attr_type,
                    attr=attr,
                    cdata=cdata,
                )
            )
        elif kind == _KIND_BOOL:
            if item_name_attr:
                attr.update(item_name_attr)
            output.element(convert_bool_valid_name(item_name, item, attr_type, attr))
        elif kind == _KIND_DICT:
            if list_headers and header_key_attr:
                attr.update(header_key_attr)
            _append_dict2xml_str(
                output,
                attr_type=attr_type,
                attr=attr,
                item=item,
                item_func=item_func,
                cdata=cdata,
                item_name=item_name,
                item_wrap=item_wrap,
                parentIsList=True,
                parent=header_key,
                list_headers=list_headers,
            )
        elif kind == _KIND_SEQUENCE:
            _append_list2xml_str(
                output,
                attr_type=attr_type,
                attr=attr,
                item=item,
                item_func=item_func,
                cdata=cdata,
                item_name=item_name,
                item_wrap=item_wrap,
                list_headers=list_headers,
            )
        elif kind == _KIND_NONE:
            if item_name_attr:
                attr.update(item_name_attr)
            output.element(convert_none_valid_name(item_name, attr_type, attr))
        elif kind == _KIND_DATETIME:
            if item_name_attr:
                attr.update(item_name_attr)
            output.element(
                convert_kv_valid_name(
                    key=item_name,
                    val=item.isoformat(),
                    attr_type=attr_type,
                    attr=attr,
                    cdata=cdata,
                )
            )
        else:
            raise TypeError(f"Unsupported data type: {item} ({type(item).__name__})")


_DATE_LIKE_TYPES = (datetime.datetime, datetime.date, datetime.time)


def convert_kv(
    key: str,
    val: str
    | int
    | float
    | numbers.Number
    | datetime.datetime
    | datetime.date
    | datetime.time,
    attr_type: bool,
    attr: dict[str, Any] | None = None,
    cdata: bool = False,
) -> str:
    """Converts a number, string, or datetime into an XML element"""
    attr = dict(attr) if attr else {}
    key, attr = make_valid_xml_name(key, attr)

    # Date-like values serialize as ISO text, matching the main serializer path.
    if isinstance(val, _DATE_LIKE_TYPES):
        val = val.isoformat()

    if attr_type:
        attr["type"] = get_xml_type(val)
    attr_string = make_attrstring(attr)
    return (
        f"<{key}{attr_string}>{wrap_cdata(val) if cdata else escape_xml(val)}</{key}>"
    )


def convert_kv_valid_name(
    key: str,
    val: str
    | int
    | float
    | numbers.Number
    | datetime.datetime
    | datetime.date
    | datetime.time,
    attr_type: bool,
    attr: dict[str, Any],
    cdata: bool = False,
) -> str:
    """Converts a scalar into an XML element when the caller already validated the key."""
    if isinstance(val, _DATE_LIKE_TYPES):
        val = val.isoformat()

    attr_string = (
        make_typed_attrstring(attr, get_xml_type(val))
        if attr_type
        else make_attrstring(attr)
    )
    return (
        f"<{key}{attr_string}>{wrap_cdata(val) if cdata else escape_xml(val)}</{key}>"
    )


def convert_bool(
    key: str,
    val: bool,
    attr_type: bool,
    attr: dict[str, Any] | None = None,
    cdata: bool = False,
) -> str:
    """Converts a boolean into an XML element"""
    attr = dict(attr) if attr else {}
    key, attr = make_valid_xml_name(key, attr)

    if attr_type:
        attr["type"] = get_xml_type(val)
    attr_string = make_attrstring(attr)
    return f"<{key}{attr_string}>{str(val).lower()}</{key}>"


def convert_bool_valid_name(
    key: str,
    val: bool,
    attr_type: bool,
    attr: dict[str, Any],
) -> str:
    """Converts a boolean when the caller already validated the key."""
    attr_string = (
        make_typed_attrstring(attr, "bool") if attr_type else make_attrstring(attr)
    )
    return f"<{key}{attr_string}>{'true' if val else 'false'}</{key}>"


def convert_none(
    key: str, attr_type: bool, attr: dict[str, Any] | None = None, cdata: bool = False
) -> str:
    """Converts a null value into an XML element"""
    attr = dict(attr) if attr else {}
    key, attr = make_valid_xml_name(key, attr)

    if attr_type:
        attr["type"] = get_xml_type(None)
    attr_string = make_attrstring(attr)
    return f"<{key}{attr_string}></{key}>"


def convert_none_valid_name(key: str, attr_type: bool, attr: dict[str, Any]) -> str:
    """Converts a null value when the caller already validated the key."""
    attr_string = (
        make_typed_attrstring(attr, "null") if attr_type else make_attrstring(attr)
    )
    return f"<{key}{attr_string}></{key}>"


@dataclass(frozen=True, slots=True)
class SerializerConfig:
    """Normalized conversion options shared by the backend selector and this engine."""

    obj: Any
    root: bool
    custom_root: str
    ids: IdsOption
    attr_type: bool
    item_wrap: bool
    item_func: Callable[[str], str]
    cdata: bool
    xml_namespaces: dict[str, Any] | None
    list_headers: bool
    xpath_format: bool
    max_output_bytes: int | None = None
    indent: str | None = None


class _XPathDocumentRenderer:
    """Render the W3C XPath 3.1 JSON-to-XML document shape."""

    def __init__(self, config: SerializerConfig) -> None:
        self._config = config

    def render(self) -> bytes:
        output = _make_writer(self._config.max_output_bytes, self._config.indent)
        output.element('<?xml version="1.0" encoding="UTF-8" ?>')
        tag_name = get_xpath31_tag_name(self._config.obj)
        if tag_name in {"map", "array"}:
            _append_xpath31(output, self._config.obj, namespace=True)
        else:
            output.start(f'<map xmlns="{XPATH_FUNCTIONS_NS}">')
            _append_xpath31(output, self._config.obj)
            output.end("</map>")
        return output.to_bytes()


# @lat: [[behavior#XML output safety]]
class _NamespaceFormatter:
    """Keep namespace emission and schema-attribute quirks in one place."""

    @staticmethod
    def format(xml_namespaces: dict[str, Any] | None) -> str:
        if xml_namespaces is None:
            return ""

        namespace_parts: list[str] = []
        for prefix, namespace_value in xml_namespaces.items():
            if prefix == "xsi":
                if not isinstance(namespace_value, dict):
                    raise ValueError("The xsi namespace value must be a mapping")
                if (
                    "schemaLocation" in namespace_value
                    and "schemaInstance" not in namespace_value
                ):
                    raise ValueError(
                        "xsi schemaLocation requires a schemaInstance namespace"
                    )
                for schema_att in namespace_value:
                    if schema_att == "schemaInstance":
                        namespace_parts.append(
                            f' xmlns:{prefix}="{escape_xml(namespace_value[schema_att])}"'
                        )
                    elif schema_att == "schemaLocation":
                        namespace_parts.append(
                            f' xsi:{schema_att}="{escape_xml(namespace_value[schema_att])}"'
                        )
            elif prefix == "xmlns":
                namespace_parts.append(f' xmlns="{escape_xml(namespace_value)}"')
            else:
                if (
                    not isinstance(prefix, str)
                    or prefix.lower().startswith("xml")
                    or not key_is_valid_xml(prefix)
                ):
                    raise ValueError(f"Invalid XML namespace prefix: {prefix}")
                namespace_parts.append(
                    f' xmlns:{prefix}="{escape_xml(namespace_value)}"'
                )
        return "".join(namespace_parts)


class _StandardDocumentRenderer:
    """Render the project-specific XML document shape."""

    def __init__(self, config: SerializerConfig) -> None:
        self._config = config

    def render(self) -> bytes:
        output = _make_writer(self._config.max_output_bytes, self._config.indent)
        if self._config.root:
            self._render_with_root(output)
        else:
            self._render_fragment(output)
        return output.to_bytes()

    def _render_with_root(self, output: _XMLWriter) -> None:
        custom_root, root_attr = make_valid_xml_name(self._config.custom_root, {})
        namespace_str = _NamespaceFormatter.format(self._config.xml_namespaces)
        output.element('<?xml version="1.0" encoding="UTF-8" ?>')
        output.start(f"<{custom_root}{make_attrstring(root_attr)}{namespace_str}>")
        _append_convert(
            output,
            self._config.obj,
            self._config.ids,
            self._config.attr_type,
            self._config.item_func,
            self._config.cdata,
            self._config.item_wrap,
            parent=custom_root,
            list_headers=self._config.list_headers,
        )
        output.end(f"</{custom_root}>")

    def _render_fragment(self, output: _XMLWriter) -> None:
        _append_convert(
            output,
            self._config.obj,
            self._config.ids,
            self._config.attr_type,
            self._config.item_func,
            self._config.cdata,
            self._config.item_wrap,
            parent="",
            list_headers=self._config.list_headers,
        )


class _SerializerEngine:
    """Choose the document renderer while keeping helper semantics local."""

    def __init__(self, config: SerializerConfig) -> None:
        self._config = config

    def render(self) -> bytes:
        if self._config.xpath_format:
            return _XPathDocumentRenderer(self._config).render()
        return _StandardDocumentRenderer(self._config).render()


# @lat: [[architecture#Conversion engine]]
def dicttoxml(
    obj: ELEMENT,
    root: bool = True,
    custom_root: str = "root",
    ids: IdsOption = None,
    attr_type: bool = True,
    item_wrap: bool = True,
    item_func: Callable[[str], str] = default_item_func,
    cdata: bool = False,
    xml_namespaces: dict[str, Any] | None = None,
    list_headers: bool = False,
    xpath_format: bool = False,
    max_output_bytes: int | None = None,
    indent: str | None = None,
) -> bytes:
    """
    Converts a python object into XML.

    :param dict obj:
        dictionary

    :param bool root:
        Default is True
        specifies wheter the output is wrapped in an XML root element

    :param custom_root:
        Default is 'root'
        allows you to specify a custom root element.

    :param ids:
        Default is None
        any truthy value gives elements unique ids.

    :param bool attr_type:
        Default is True
        specifies whether elements get a data type attribute.

    :param bool item_wrap:
        Default is True
        specifies whether to nest items in array in <item/> Example if True

        ..code-block:: python

            data = {'bike': ['blue', 'green']}

        .. code-block:: xml

            <bike>
            <item>blue</item>
            <item>green</item>
            </bike>

        Example if False

        ..code-block:: python

            data = {'bike': ['blue', 'green']}

        ..code-block:: xml

            <bike>blue</bike>
            <bike>green</bike>'

    :param item_func:
        items in a list. Default is 'item'
        specifies what function should generate the element name for

    :param bool cdata:
        Default is False
        specifies whether string values should be wrapped in CDATA sections.

    :param xml_namespaces:
        is a dictionary where key is xmlns prefix and value the urn, Default is {}. Example:

        .. code-block:: python

            { 'flex': 'http://www.w3.org/flex/flexBase', 'xsl': "http://www.w3.org/1999/XSL/Transform"}

        results in

        .. code-block:: xml

            <root xmlns:xsl="http://www.w3.org/1999/XSL/Transform" xmlns:flex="http://www.w3.org/flex/flexBase">

    :param bool list_headers:
        Default is False
        Repeats the header for every element in a list. Example if True:

        .. code-block:: python

            "Bike": [
            {'frame_color': 'red'},
            {'frame_color': 'green'}
            ]}

        results in

        .. code-block:: xml

            <Bike><frame_color>red</frame_color></Bike>
            <Bike><frame_color>green</frame_color></Bike>

    :param bool xpath_format:
        Default is False
        When True, produces XPath 3.1 json-to-xml compliant output as specified
        by W3C (https://www.w3.org/TR/xpath-functions-31/#func-json-to-xml).
        Uses type-based element names (map, array, string, number, boolean, null)
        with key attributes and the http://www.w3.org/2005/xpath-functions namespace.

    :param max_output_bytes:
        Optional exact UTF-8 byte limit enforced while serializing.

    :param indent:
        Optional indentation unit, such as two spaces. When given, the
        serializer emits indented output directly instead of returning
        compact markup that would have to be reformatted afterwards.

        Example:

        .. code-block:: python

            {"name": "John", "age": 30}

        results in

        .. code-block:: xml

            <map xmlns="http://www.w3.org/2005/xpath-functions">
              <string key="name">John</string>
              <number key="age">30</number>
            </map>

    Dictionaries-keys with special char '@' has special meaning:
    @attrs: This allows custom xml attributes:

    .. code-block:: python

        {'@attr':{'a':'b'}, 'x':'y'}

    results in

    .. code-block:: xml

        <root a="b"><x>y</x></root>

    @flat: If a key ends with @flat (or dict contains key '@flat'),
    encapsulating node is omitted. Similar to item_wrap.
    @val: @attrs requires complex dict type. If primitive type should be used, then @val is used as key.
    To add custom xml-attributes on a list {'list': [4, 5, 6]}, you do this:

    .. code-block:: python

        {'list': {'@attrs': {'a':'b','c':'d'}, '@val': [4, 5, 6]}

    which results in

    .. code-block:: xml

        <list a="b" c="d"><item>4</item><item>5</item><item>6</item></list>

    """
    config = SerializerConfig(
        obj=obj,
        root=root,
        custom_root=custom_root,
        ids=ids,
        attr_type=attr_type,
        item_wrap=item_wrap,
        item_func=item_func,
        cdata=cdata,
        xml_namespaces=xml_namespaces,
        list_headers=list_headers,
        xpath_format=xpath_format,
        max_output_bytes=max_output_bytes,
        indent=indent,
    )
    return serialize(config)


def serialize(config: SerializerConfig) -> bytes:
    """Render an already normalized configuration; see :func:`dicttoxml`."""
    return _SerializerEngine(config).render()
