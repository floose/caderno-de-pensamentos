"""Renderiza Markdown seguro para visualização local, sem alterar a fonte salva."""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
import re
import secrets

from markdown import markdown

MAX_PREVIEW_CHARACTERS = 1_048_576
MAX_PREVIEW_SEGMENTS = 20_000
_INLINE_MATH = re.compile(r"(?<!\\)\$(?!\$)([^$\n]+?)(?<!\\)\$(?!\$)")
_INLINE_CODE = re.compile(r"(?<!\\)(`+).*?\1")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


@dataclass(frozen=True)
class PreviewSegment:
    """Trecho textual estilizado derivado do Markdown."""

    text: str = ""
    styles: frozenset[str] = frozenset()


def render_markdown(source: str) -> tuple[PreviewSegment, ...]:
    """Converte a fonte em texto estilizado; fórmulas ficam literais, sem executar HTML.

    Não altera a fonte, acessa arquivos ou rede, nem rasteriza expressões.
    Entradas acima do limite retornam um aviso; a saída tem segmentos limitados."""
    if len(source) > MAX_PREVIEW_CHARACTERS:
        return (_notice_segment(),)
    transformed, formulas = _protect_literal_formulas(source)
    rendered = markdown(transformed, extensions=("fenced_code", "tables", "sane_lists"))
    parser = _PreviewHTMLParser(formulas)
    parser.feed(rendered)
    parser.close()
    return tuple(parser.segments)


def _notice_segment() -> PreviewSegment:
    return PreviewSegment(
        "Visualização limitada a 1 MiB. O texto original continua disponível em Editar.",
        frozenset({"notice"}),
    )


def _protect_literal_formulas(source: str) -> tuple[str, dict[str, str]]:
    """Protege delimitadores e conteúdo de fórmulas contra a formatação Markdown.

    A tabela é local à chamada; nada é avaliado, renderizado ou guardado em cache.
    Blocos e spans de código continuam sob responsabilidade do Markdown.
    """
    formulas = {}
    output = []
    lines = source.splitlines(keepends=True)
    fenced = None
    inline_code_ticks = None
    index = 0
    while index < len(lines):
        line = lines[index]
        fence_match = _FENCE.match(line)
        if fenced is not None:
            output.append(line)
            if fence_match and fence_match.group(1)[0] == fenced[0] and len(fence_match.group(1)) >= fenced[1]:
                fenced = None
        elif fence_match:
            fenced = fence_match.group(1)[0], len(fence_match.group(1))
            output.append(line)
        elif inline_code_ticks is not None:
            closing = _find_backtick_run(line, inline_code_ticks)
            if closing is None:
                output.append(line)
            else:
                output.append(line[:closing.end()])
                output.append(_replace_inline_math(line[closing.end():], formulas))
                inline_code_ticks = None
        elif line.startswith(("    ", "\t")):
            output.append(line)
        elif line.strip() == "$$":
            index = _replace_math_block(lines, index, output, formulas)
        elif line.lstrip().startswith("$$") and line.rstrip().endswith("$$"):
            _replace_single_math_block(line, output, formulas)
        else:
            opening = _unclosed_backtick_run(line)
            if opening is None:
                output.append(_replace_inline_math(line, formulas))
            else:
                output.append(_replace_inline_math(line[:opening.start()], formulas))
                output.append(line[opening.start():])
                inline_code_ticks = opening.group(0)
        index += 1
    return "".join(output), formulas


def _find_backtick_run(line, ticks):
    return next((match for match in re.finditer(r"(?<!`)`+(?!`)", line)
                 if len(match.group(0)) == len(ticks)), None)


def _unclosed_backtick_run(line):
    runs = list(re.finditer(r"(?<!`)`+(?!`)", line))
    index = 0
    while index < len(runs):
        run = runs[index]
        closing = next((i for i in range(index + 1, len(runs))
                        if len(runs[i].group(0)) == len(run.group(0))), None)
        if closing is None:
            return run
        index = closing + 1
    return None


def _replace_math_block(lines, start, output, formulas):
    end = next((i for i in range(start + 1, len(lines)) if lines[i].strip() == "$$"), None)
    if end is None:
        output.append(lines[start])
        return start
    source = "".join(lines[start:end + 1])
    output.append(_literal_placeholder(formulas, source, "div"))
    return end


def _replace_single_math_block(line, output, formulas):
    stripped = line.strip()
    if not stripped[2:-2].strip():
        output.append(line)
        return
    output.append(_literal_placeholder(formulas, line, "div"))
    if line.endswith("\n"):
        output.append("\n")


def _replace_inline_math(line, formulas):
    """Protege fórmulas somente fora dos spans de código, sem marcadores textuais."""
    output = []
    start = 0
    for match in _INLINE_CODE.finditer(line):
        output.append(_replace_math_text(line[start:match.start()], formulas))
        output.append(match.group(0))
        start = match.end()
    output.append(_replace_math_text(line[start:], formulas))
    return "".join(output)


def _replace_math_text(text, formulas):
    return _INLINE_MATH.sub(
        lambda match: _literal_placeholder(formulas, match.group(0), "span"),
        text,
    )


def _literal_placeholder(formulas, source, tag):
    identifier = secrets.token_hex(16)
    formulas[identifier] = source
    return f'<{tag} data-caderno-literal="{identifier}"></{tag}>'


class _PreviewHTMLParser(HTMLParser):
    """Interpreta somente tags estruturais; atributos nunca viram ações do sistema."""

    _blocked = {"script", "style", "iframe", "object", "embed", "svg", "form"}
    _styles = {
        "strong": "bold", "b": "bold", "em": "italic", "i": "italic",
        "del": "strike", "s": "strike", "code": "code", "pre": "code",
        "a": "link", "blockquote": "quote",
        "h1": "heading1", "h2": "heading2", "h3": "heading3",
        "h4": "heading4", "h5": "heading5", "h6": "heading6",
    }

    def __init__(self, formulas):
        super().__init__(convert_charrefs=True)
        self.formulas = formulas
        self.segments = []
        self.active = []
        self.ignored = []
        self.item_depth = 0

    def handle_starttag(self, tag, attrs):
        if self.ignored:
            if tag in self._blocked:
                self.ignored.append(tag)
            return
        if tag in self._blocked:
            self.ignored.append(tag)
            return
        attributes = dict(attrs)
        if tag in {"span", "div"} and attributes.get("data-caderno-literal"):
            self._append(self.formulas.get(attributes["data-caderno-literal"], ""), self._current_styles())
            return
        if tag == "img":
            alternative = attributes.get("alt", "")
            if alternative:
                self._append(f"[imagem: {alternative}]", self._current_styles())
            return
        self._start_block(tag)
        if tag == "li":
            self.item_depth += 1
            self._append("• " if self.item_depth else "", ("list",))
        style = self._styles.get(tag)
        if style:
            self.active.append((tag, style))

    def handle_endtag(self, tag):
        if self.ignored:
            if tag == self.ignored[-1]:
                self.ignored.pop()
            return
        for index in range(len(self.active) - 1, -1, -1):
            if self.active[index][0] == tag:
                del self.active[index]
                break
        if tag == "li":
            self.item_depth = max(0, self.item_depth - 1)
        self._end_block(tag)

    def handle_data(self, data):
        if not self.ignored:
            self._append(data, self._current_styles())

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def _start_block(self, tag):
        if tag in {"p", "pre", "blockquote", "ul", "ol", "table", "tr", "hr"} or tag in {
            f"h{level}" for level in range(1, 7)
        }:
            self._newline()
        if tag == "hr":
            self._append("────────────────────────", frozenset({"rule"}))
            self._newline()

    def _end_block(self, tag):
        if tag in {"p", "pre", "blockquote", "li", "tr", "table", "hr"} or tag in {
            f"h{level}" for level in range(1, 7)
        }:
            self._newline()

    def _current_styles(self):
        styles = [style for _tag, style in self.active]
        return frozenset(styles)

    def _append(self, text, styles):
        if text:
            styles = frozenset(styles)
            if len(self.segments) < MAX_PREVIEW_SEGMENTS - 1:
                self.segments.append(PreviewSegment(text, styles))
            elif len(self.segments) == MAX_PREVIEW_SEGMENTS - 1:
                self.segments.append(PreviewSegment(
                    "Pré-visualização abreviada; o texto completo continua disponível em Editar.",
                    frozenset({"notice"}),
                ))

    def _newline(self):
        if not self.segments or not self.segments[-1].text.endswith("\n"):
            self._append("\n", frozenset())
