"""Read common single-line Markdown destinations and literal shell examples."""

from __future__ import annotations

from collections.abc import Iterator
import re

_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_TICKS = re.compile(r"`+")
_MARKER = re.compile(r"`+|<!--")
_DEFINITION = re.compile(r"^ {0,3}\[[^\]\n]+\]:[ \t]*(.+)")
_ESCAPES = re.compile(r"\\([()<>\\ ])")
_SHELL = {"sh", "shell", "shellscript", "console", "bash", "zsh", "powershell", "pwsh"}


def _mask_spans(line: str, comment: bool) -> tuple[str, list[str], bool]:
    """An inline code span can quote a comment opener and vice versa."""
    following = {}
    closes = {}
    for match in reversed(list(_TICKS.finditer(line))):
        width = match.end() - match.start()
        if width in following:
            closes[match.start()] = following[width]
        following[width] = match.start()

    body, code = [], []
    start = 0
    while start < len(line):
        if comment:
            end = line.find("-->", start)
            if end == -1:
                break
            start, comment = end + 3, False
            body.append(" ")
            continue
        token = _MARKER.search(line, start)
        if not token:
            body.append(line[start:])
            break
        body.append(line[start:token.start()])
        start = token.end()
        if token[0] == "<!--":
            comment = True
        elif token.start() in closes:
            end = closes[token.start()]
            code.append(line[start:end].strip())
            body.append(" ")
            start = end + len(token[0])
        else:
            body.append(token[0])
    return "".join(body), code, comment


def lines(text: str) -> Iterator[tuple[int, str, list[str]]]:
    """Yield line number, prose with inline examples masked, and command candidates."""
    fence = ""
    shell = comment = False
    for number, raw in enumerate(text.splitlines(), 1):
        marker = _FENCE.match(raw)
        if fence:
            if (marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence)
                    and not marker[2].strip()):
                fence = ""
            elif shell:
                yield number, "", [raw.strip()]
            continue
        if marker and not comment:
            fence = marker[1]
            shell = (marker[2].strip().lower().split() or [""])[0] in _SHELL
            continue

        visible, examples, comment = _mask_spans(raw, comment)
        yield number, visible, examples


def _destination(text: str, start: int, definition: bool) -> tuple[str, int]:
    """Read a path, respecting escapes, nested parentheses, angle brackets and titles."""
    size = len(text)
    while start < size and text[start] in " \t":
        start += 1
    angle = text.startswith("<", start)
    start += int(angle)
    i, depth = start, 0
    while i < size:
        c = text[i]
        if c == "\\" and i + 1 < size and text[i + 1] in "()<>\\ ":
            i += 2
            continue
        if angle:
            if c == ">":
                break
        elif c.isspace():
            break
        elif c == "(":
            depth += 1
        elif c == ")":
            if not depth:
                break
            depth -= 1
        i += 1
    if depth or (angle and i == size):
        return "", i
    target = _ESCAPES.sub(r"\1", text[start:i])
    i += int(angle)
    if not definition:
        while i < size and text[i] in " \t":
            i += 1
        if i < size and text[i] in ("\"", "'", "("):
            delimiter = ")" if text[i] == "(" else text[i]
            end = text.find(delimiter, i + 1)
            if end == -1:
                return "", size
            i = end + 1
            while i < size and text[i] in " \t":
                i += 1
        if not text.startswith(")", i):
            return "", i
        i += 1
    return target, i


def destinations(prose: str) -> Iterator[str]:
    definition = _DEFINITION.match(prose)
    if definition:
        target, _ = _destination(prose, definition.start(1), True)
        if target:
            yield target
        return
    position = depth = 0
    while position < len(prose):
        char = prose[position]
        position += 1
        if char == "\\":
            position += 1
        elif char == "[":
            depth += 1
        elif char == "]" and depth:
            depth -= 1
            if prose.startswith("(", position):
                target, position = _destination(prose, position + 1, False)
                if target:
                    yield target
