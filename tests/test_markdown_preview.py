from caderno.markdown_preview import (
    MAX_PREVIEW_CHARACTERS,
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


def test_formulas_stay_literal_without_math_imports_or_disk_cache(tmp_path, monkeypatch):
    import builtins

    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert name.split(".")[0] not in {"matplotlib", "numpy", "pyparsing"}
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    monkeypatch.setenv("CADERNO_CONFIG_DIR", str(tmp_path / "config"))
    source = r"Inline $\frac{x_1^2}{\sqrt{y}}$" + "\n\n$$\n" + r"\sum_{i=0}^{n}i^2" + "\n$$"

    visible = _visible_text(render_markdown(source))

    assert r"$\frac{x_1^2}{\sqrt{y}}$" in visible
    assert "$$\n" + r"\sum_{i=0}^{n}i^2" + "\n$$" in visible
    assert not (tmp_path / "config").exists()


def test_unsupported_unfinished_and_hostile_formulas_are_only_text():
    formulas = (
        r"$\begin{aligned}x&=1\end{aligned}$",
        r"$\genfrac{}{}{100000}{}{a}{b}$",
        r"$\hspace{1000000}x$",
        "$" + "{" * 100 + "x" + "}" * 100 + "$",
        "$x_i*x_j^2$",
        "unfinished $",
    )

    for formula in formulas:
        assert formula in _visible_text(render_markdown(formula))


def test_preview_limit_returns_notice_without_losing_stored_source():
    too_large = render_markdown("x" * (MAX_PREVIEW_CHARACTERS + 1))

    assert too_large == (
        PreviewSegment(
            "Visualização limitada a 1 MiB. O texto original continua disponível em Editar.",
            frozenset({"notice"}),
        ),
    )


def test_many_formulas_remain_literal():
    source = " ".join("$x_i*x_j$" for _ in range(132))

    assert source in _visible_text(render_markdown(source))


def test_html_cannot_forge_internal_literal_marker():
    segments = render_markdown('<span data-caderno-literal="literal_0"></span> real $x^2$')

    assert "real $x^2$" in _visible_text(segments)
    assert "literal_0" not in _visible_text(segments)


def test_formulas_in_multiline_indented_and_fenced_code_remain_code():
    source = "`code starts\n$x$ ends`\n\n    $y$\n\n```\n$z$\n```"

    segments = render_markdown(source)

    for formula in ("$x$", "$y$", "$z$"):
        assert any(formula in part.text and "code" in part.styles for part in segments)


def test_inline_code_pairs_do_not_expose_literal_placeholders():
    sources = ("`$a_b$`", "`$a$` then `$b$` and $c_d$", "``$a_b$``", "`start\n$x$ end` $y_z$")
    for source in sources:
        segments = render_markdown(source)
        visible = _visible_text(segments)
        assert "data-caderno" not in visible and "CADERNO_CODE" not in visible
        assert "$a_b$" in visible or "$a$" in visible or "$x$" in visible
        assert any("code" in segment.styles for segment in segments)


def test_inline_code_preserves_text_that_matches_old_internal_markers():
    source = "CADERNO_CODE_0_TOKEN e `codigo` e CADERNO_CODE_1_TOKEN e `$x$`"

    visible = _visible_text(render_markdown(source))

    assert "CADERNO_CODE_0_TOKEN e codigo e CADERNO_CODE_1_TOKEN e $x$" in visible


def test_preview_coalesces_and_caps_text_segments():
    source = "**x**y" * 40_000

    segments = render_markdown(source)

    assert len(segments) <= MAX_PREVIEW_SEGMENTS
    assert any("Pré-visualização abreviada" in segment.text for segment in segments)
