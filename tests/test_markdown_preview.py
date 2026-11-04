from caderno.markdown_preview import (
    MAX_FORMULA_CHARACTERS,
    MAX_FORMULA_NESTING,
    MAX_PREVIEW_CHARACTERS,
    MAX_FORMULAS_PER_PREVIEW,
    MAX_PREVIEW_SEGMENTS,
    PreviewSegment,
    render_markdown,
)


def _visible_text(segments):
    return "".join(segment.text for segment in segments)


def test_markdown_preview_formats_text_code_and_links_without_navigation():
    source = (
        "# Título sintético\n\n**forte** e *ênfase*.\n\n"
        "```python\nprint('<script>')\n```\n\n"
        "[rótulo](https://example.invalid)"
    )

    segments = render_markdown(source)

    assert "Título sintético" in _visible_text(segments)
    assert any("bold" in segment.styles for segment in segments)
    assert any("italic" in segment.styles for segment in segments)
    assert any("code" in segment.styles for segment in segments)
    assert "rótulo" in _visible_text(segments)
    assert "https://example.invalid" not in _visible_text(segments)


def test_raw_html_dangerous_elements_are_not_rendered_or_executed():
    segments = render_markdown(
        '<script>alert("synthetic")</script><img src="file:///private/data" alt="anexo">'
    )

    visible = _visible_text(segments)
    assert "alert" not in visible
    assert "private/data" not in visible
    assert "[imagem: anexo]" in visible


def test_math_preview_typesets_supported_inline_and_block_equations(tmp_path, monkeypatch):
    monkeypatch.setenv("CADERNO_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.delenv("MPLCONFIGDIR", raising=False)
    source = r"Inline $\frac{x_1^2}{\sqrt{y}}$" + "\n\n" + "$$\n" + r"\sum_{i=0}^{n}i^2" + "\n$$"

    segments = render_markdown(source)

    images = [segment.image for segment in segments if segment.image is not None]
    assert len(images) == 2
    assert all(image.width > 0 and image.height > 0 for image in images)
    assert all(image.mode == "RGBA" for image in images)
    assert (tmp_path / "config" / "Caderno de Pensamentos" / "mathtext").is_dir()


def test_unsupported_or_malformed_math_stays_literal(tmp_path, monkeypatch):
    monkeypatch.setenv("CADERNO_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.delenv("MPLCONFIGDIR", raising=False)
    source = r"Unsupported $\begin{aligned}x&=1\end{aligned}$ and unfinished $"

    segments = render_markdown(source)

    assert source in _visible_text(segments)
    assert not any(segment.image is not None for segment in segments)


def test_large_preview_and_equations_fall_back_without_losing_source():
    too_large = render_markdown("x" * (MAX_PREVIEW_CHARACTERS + 1))
    long_formula = "$" + ("x" * (MAX_FORMULA_CHARACTERS + 1)) + "$"
    nested_formula = "$" + ("{" * (MAX_FORMULA_NESTING + 1)) + "x" + ("}" * (MAX_FORMULA_NESTING + 1)) + "$"

    assert too_large == (
        PreviewSegment(
            "Visualização limitada a 1 MiB. O texto original continua disponível em Editar.",
            frozenset({"notice"}),
        ),
    )
    assert long_formula in _visible_text(render_markdown(long_formula))
    assert nested_formula in _visible_text(render_markdown(nested_formula))


def test_formula_extraction_is_bounded_and_preserves_remaining_source():
    source = " ".join("$x$" for _ in range(MAX_FORMULAS_PER_PREVIEW + 100))

    segments = render_markdown(source)

    assert sum(segment.image is not None for segment in segments) <= MAX_FORMULAS_PER_PREVIEW
    assert _visible_text(segments).count("$x$") >= 100


def test_html_cannot_forge_internal_formula_marker():
    segments = render_markdown(
        '<span data-caderno-math="math_0"></span> real $x^2$'
    )

    assert sum(segment.image is not None for segment in segments) == 1


def test_dimension_commands_are_rejected_before_rasterization(monkeypatch):
    import caderno.markdown_preview as preview

    def unexpected_parser_call():
        raise AssertionError("MathText não deve rasterizar comandos dimensionais")

    monkeypatch.setattr(preview, "_get_mathtext_parser", unexpected_parser_call)
    source = r"Unsafe $\hspace{1000}x$ stays literal"

    segments = render_markdown(source)

    assert source in _visible_text(segments)
    assert not any(segment.image is not None for segment in segments)


def test_math_is_not_replaced_inside_multiline_or_indented_code():
    source = "`code starts\n$x$ ends`\n\n    $y$"

    segments = render_markdown(source)

    assert "$x$" in _visible_text(segments)
    assert "$y$" in _visible_text(segments)
    assert not any(segment.image is not None for segment in segments)


def test_preview_coalesces_and_caps_text_segments():
    source = "**x**y" * 40_000

    segments = render_markdown(source)

    assert len(segments) <= MAX_PREVIEW_SEGMENTS
    assert any("Pré-visualização abreviada" in segment.text for segment in segments)
