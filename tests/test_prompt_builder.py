"""Unit tests for the Guided Prompt Builder catalog and prompt composer."""

from __future__ import annotations

from google_flow_image.prompt_builder import (
    CATEGORIES,
    PRESETS,
    STYLES,
    compose_prompt,
    get_builder_catalog,
)


def test_compose_prompt_combines_category_style_and_modifiers() -> None:
    result = compose_prompt(
        "Ly cà phê sữa đá trên bàn đá",
        category="product",
        style="realistic",
        lighting="morning",
        camera="macro",
        mood="minimal",
    )
    assert "Commercial product photography of Ly cà phê sữa đá trên bàn đá" in result
    assert "photorealistic" in result
    assert "morning sunlight" in result
    assert "macro" in result
    assert "minimalist" in result
    assert "no watermarks" in result


def test_compose_prompt_handles_sketch_and_3d_styles() -> None:
    p3d = compose_prompt("Chú mèo phi hành gia", category="logo", style="3d")
    assert "3D render" in p3d

    psketch = compose_prompt("Quán cafe Hội An", category="architecture", style="sketch")
    assert "pencil and ink sketch" in psketch


def test_compose_prompt_empty_returns_empty() -> None:
    assert compose_prompt("   ", category="product", style="realistic") == ""


def test_builder_catalog_presets_reference_valid_ids() -> None:
    catalog = get_builder_catalog()
    cat_ids = {c.id for c in CATEGORIES}
    style_ids = {s.id for s in STYLES}
    assert len(catalog["categories"]) >= 6
    assert len(catalog["styles"]) >= 8
    assert len(catalog["presets"]) >= 6
    for preset in PRESETS:
        assert preset.category in cat_ids
        assert preset.style in style_ids
