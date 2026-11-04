"""Renderiza Markdown seguro para visualização local, sem alterar a fonte salva."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import secrets

from markdown import markdown
from PIL import Image
from pyparsing import ParseBaseException

MAX_PREVIEW_CHARACTERS = 1_048_576
MAX_FORMULA_CHARACTERS = 512
MAX_FORMULA_NESTING = 32
MAX_FORMULAS_PER_PREVIEW = 32
MAX_FORMULA_PIXELS = 500_000
MAX_PREVIEW_MATH_PIXELS = 2_000_000
MAX_CACHE_MATH_PIXELS = 1_000_000
MAX_CACHE_ITEMS = 32
MAX_PREVIEW_SEGMENTS = 20_000
MATH_DPI = 110
MATH_STYLE = ("stix", "serif", "#202622")
_INLINE_MATH = re.compile(r"(?<!\\)\$(?!\$)([^$\n]+?)(?<!\\)\$(?!\$)")
_INLINE_CODE = re.compile(r"(?<!\\)(`+).*?\1")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_MATH_CACHE = OrderedDict()
_MATH_CACHE_PIXELS = 0
_MATH_PARSER = None
_DIMENSION_COMMAND = re.compile(r"\\(?:hspace|vspace|kern|rule)\b")


@dataclass(frozen=True)
class PreviewSegment:
    """Trecho textual estilizado ou imagem matemática derivada do Markdown."""

    text: str = ""
    styles: frozenset[str] = frozenset()
    image: Image.Image | None = None


@dataclass(frozen=True)
class _Formula:
    source: str
    expression: str
    block: bool


def render_markdown(source: str) -> tuple[PreviewSegment, ...]:
    """Converte uma cópia da fonte em segmentos visuais sem executar HTML ou links."""
    if len(source) > MAX_PREVIEW_CHARACTERS:
        return (_notice_segment(),)
    transformed, formulas = _replace_math(source)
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


def _replace_math(source: str) -> tuple[str, dict[str, _Formula]]:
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
    for index, run in enumerate(runs):
        if not any(len(other.group(0)) == len(run.group(0)) for other in runs[index + 1:]):
            return run
    return None


def _replace_math_block(lines, start, output, formulas):
    end = next((i for i in range(start + 1, len(lines)) if lines[i].strip() == "$$"), None)
    if end is None:
        output.append(lines[start])
        return start
    source = "".join(lines[start:end + 1])
    expression = "\n".join(line.rstrip("\r\n") for line in lines[start + 1:end])
    output.append(_math_placeholder(formulas, source, expression, True, "div"))
    return end


def _replace_single_math_block(line, output, formulas):
    stripped = line.strip()
    expression = stripped[2:-2].strip()
    if not expression:
        output.append(line)
        return
    output.append(_math_placeholder(formulas, line, expression, True, "div"))
    if line.endswith("\n"):
        output.append("\n")


def _replace_inline_math(line, formulas):
    code_spans = []

    def hide_code(match):
        token = f"CADERNO_CODE_{len(code_spans)}_TOKEN"
        code_spans.append((token, match.group(0)))
        return token

    masked = _INLINE_CODE.sub(hide_code, line)
    replaced = _INLINE_MATH.sub(
        lambda match: _math_placeholder(formulas, match.group(0), match.group(1), False, "span"),
        masked,
    )
    for token, source in code_spans:
        replaced = replaced.replace(token, source)
    return replaced


def _math_placeholder(formulas, source, expression, block, tag):
    if len(formulas) >= MAX_FORMULAS_PER_PREVIEW:
        return source
    identifier = secrets.token_hex(16)
    formulas[identifier] = _Formula(source, expression, block)
    return f'<{tag} data-caderno-math="{identifier}"></{tag}>'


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
        self.math_pixels = 0
        self.formula_count = 0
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
        if tag in {"span", "div"} and attributes.get("data-caderno-math"):
            self._insert_formula(attributes["data-caderno-math"])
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

    def _insert_formula(self, identifier):
        formula = self.formulas.get(identifier)
        if formula is None:
            return
        if len(self.segments) >= MAX_PREVIEW_SEGMENTS:
            self._append(formula.source, frozenset({"math_fallback"}))
            return
        self.formula_count += 1
        if self.formula_count > MAX_FORMULAS_PER_PREVIEW:
            self._append(formula.source, frozenset({"math_fallback"}))
            return
        image = self._render_formula(formula)
        if image is None:
            self._append(formula.source, frozenset({"math_fallback"}))
        else:
            self.math_pixels += image.width * image.height
            self.segments.append(PreviewSegment(image=image, styles=frozenset({"math"})))

    def _render_formula(self, formula):
        if len(formula.expression) > MAX_FORMULA_CHARACTERS:
            return None
        if self.math_pixels >= MAX_PREVIEW_MATH_PIXELS:
            return None
        image = _render_math_image(formula.expression)
        if image is None or self.math_pixels + image.width * image.height > MAX_PREVIEW_MATH_PIXELS:
            return None
        return image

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


def _render_math_image(expression: str) -> Image.Image | None:
    if (
        len(expression) > MAX_FORMULA_CHARACTERS
        or _formula_nesting_exceeds_limit(expression)
        or _DIMENSION_COMMAND.search(expression)
    ):
        return None
    global _MATH_CACHE_PIXELS
    key = (expression, MATH_DPI, MATH_STYLE)
    cached = _MATH_CACHE.get(key)
    if cached is not None:
        _MATH_CACHE.move_to_end(key)
        return cached
    try:
        parser = _get_mathtext_parser()
        import matplotlib
        from matplotlib.font_manager import FontProperties

        with matplotlib.rc_context({
            "mathtext.fontset": MATH_STYLE[0], "text.color": MATH_STYLE[2], "text.usetex": False,
        }):
            parsed = parser.parse(
                f"${expression}$", dpi=MATH_DPI,
                prop=FontProperties(family=MATH_STYLE[1], size=12),
            )
    except (ParseBaseException, ValueError, RuntimeError, OSError):
        return None
    width, height = parsed.image.shape[1], parsed.image.shape[0]
    if width <= 0 or height <= 0 or width * height > MAX_FORMULA_PIXELS:
        return None
    image = Image.fromarray(parsed.image).convert("RGBA")
    _cache_math_image(key, image)
    return image


def _formula_nesting_exceeds_limit(expression: str) -> bool:
    depth = 0
    for character in expression:
        if character == "{":
            depth += 1
            if depth > MAX_FORMULA_NESTING:
                return True
        elif character == "}":
            depth = max(depth - 1, 0)
    return False


def _cache_math_image(key, image):
    global _MATH_CACHE_PIXELS
    pixels = image.width * image.height
    if pixels > MAX_CACHE_MATH_PIXELS:
        return
    while _MATH_CACHE and (
        len(_MATH_CACHE) >= MAX_CACHE_ITEMS or _MATH_CACHE_PIXELS + pixels > MAX_CACHE_MATH_PIXELS
    ):
        _old_key, old_image = _MATH_CACHE.popitem(last=False)
        _MATH_CACHE_PIXELS -= old_image.width * old_image.height
    _MATH_CACHE[key] = image
    _MATH_CACHE_PIXELS += pixels


def _get_mathtext_parser():
    global _MATH_PARSER
    if _MATH_PARSER is None:
        os.environ["MPLCONFIGDIR"] = str(_private_mathtext_directory())
        import matplotlib

        matplotlib.use("Agg")
        from matplotlib.mathtext import MathTextParser

        _MATH_PARSER = MathTextParser("agg")
    return _MATH_PARSER


def _private_mathtext_directory() -> Path:
    """Prepara cache somente de fontes em diretório privado de configuração do app."""
    from .preferences import preferences_directory

    root = preferences_directory()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if root.is_symlink():
        raise OSError("Diretório de configuração inválido")
    os.chmod(root, 0o700)
    directory = root / "mathtext"
    directory.mkdir(exist_ok=True, mode=0o700)
    if directory.is_symlink():
        raise OSError("Diretório de cache matemático inválido")
    os.chmod(directory, 0o700)
    return directory
