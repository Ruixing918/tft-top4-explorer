"""Display names never merge analysis identities or fabricate unknown labels."""

from tft_explorer.analysis import FeatureKey
from tft_explorer.catalog import FeatureCatalog, is_unique_trait


def test_localized_name_and_english_fallback_preserve_exact_id():
    catalog = FeatureCatalog({"traits": {"A": {"en": "Alpha", "zh": "测试羁绊"}}, "items": {"X": {"en": "Example item"}}})
    assert catalog.name(FeatureKey("trait", "A"), "zh") == "测试羁绊"
    assert catalog.name(FeatureKey("item", "X"), "zh") == "Example item"
    assert catalog.name(FeatureKey("item", "UNKNOWN"), "zh") == "UNKNOWN"
    assert catalog.matches(FeatureKey("trait", "A"), "ALPHA")
    assert catalog.matches(FeatureKey("trait", "A"), "测试")


def test_duplicate_names_are_qualified_without_merging_namespaces():
    catalog = FeatureCatalog({"traits": {"A": {"en": "Same"}, "B": {"en": "Same"}}, "items": {"A": {"en": "Different item"}}})
    assert catalog.label(FeatureKey("trait", "A"), "en") == "Same · A"
    assert catalog.label(FeatureKey("trait", "B"), "en") == "Same · B"
    assert catalog.label(FeatureKey("item", "A"), "en") == "Different item"


def test_unique_trait_display_filter_is_explicit_and_kind_specific():
    assert is_unique_trait(FeatureKey("trait", "TEST_Unit_UniqueTrait"))
    assert not is_unique_trait(FeatureKey("item", "TEST_Unit_UniqueTrait"))
    assert not is_unique_trait(FeatureKey("trait", "TEST_Other"))


def test_set19_unique_trait_wrapper_is_cleaned_without_changing_identity():
    identifier = "DA_Teemo19_UniqueTrait"
    key = FeatureKey("trait", identifier)
    catalog = FeatureCatalog({"traits": {identifier: {"en": "Hype Man", "zh": "气氛大王"}}})
    assert catalog.label(key, "en") == "Teemo"
    assert catalog.label(key, "zh") == "Teemo"
    assert catalog.matches(key, "teemo")
    assert catalog.matches(key, "Hype Man")
    assert key.identifier == identifier
    assert is_unique_trait(key)
    assert FeatureCatalog().name(key) == "Teemo"


def test_cleanup_is_limited_to_complete_set19_trait_wrappers():
    catalog = FeatureCatalog()
    assert catalog.name(FeatureKey("trait", "DA_Akali_TrueDamage19_UniqueTrait")) == "Akali_TrueDamage"
    for kind, identifier in (
        ("item", "DA_Teemo19_UniqueTrait"),
        ("trait", "DA_Teemo20_UniqueTrait"),
        ("trait", "DA_Teemo19"),
        ("trait", "OTHER_DA_Teemo19_UniqueTrait"),
    ):
        assert catalog.name(FeatureKey(kind, identifier)) == identifier
