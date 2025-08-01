import os
from typing import Optional
from PySide6.QtCore import QRegularExpression
from PySide6.QtGui import (
    QSyntaxHighlighter,
    QTextCharFormat,
    QColor,
    QFont,
    QTextDocument,
)


def get_highlighter_for_filename(
    filename: Optional[str], document: QTextDocument
) -> Optional[QSyntaxHighlighter]:
    """Factory function to get the appropriate syntax highlighter for a file."""
    if not filename:
        return None
    _, ext = os.path.splitext(filename)
    ext = ext.lower()
    if ext == ".py":
        return PythonHighlighter(document)
    if ext in (".js", ".jsx", ".ts", ".tsx"):
        return JavaScriptTSHighlighter(document)
    return None  # No highlighter for this file type


class JavaScriptTSHighlighter(QSyntaxHighlighter):
    """A basic syntax highlighter for JS/TS/JSX/TSX."""

    def __init__(self, parent: QTextDocument):
        super().__init__(parent)

        self.highlighting_rules = []

        # Keywords
        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor("#569cd6"))  # VSCode Blue
        keywords = [
            r"\b(as|async|await|break|case|catch|class|const|continue|debugger|"
            r"default|delete|do|else|enum|export|extends|finally|for|from|function|"
            r"if|implements|import|in|instanceof|interface|let|new|package|private|"
            r"protected|public|return|static|super|switch|this|throw|try|typeof|"
            r"var|void|while|with|yield)\b"
        ]
        self.highlighting_rules.extend(
            (QRegularExpression(pattern), keyword_format) for pattern in keywords
        )

        # Types and special values
        type_format = QTextCharFormat()
        type_format.setForeground(QColor("#4ec9b0"))  # VSCode Teal
        types = [
            r"\b(any|boolean|number|string|symbol|void|never|object|unknown|type|readonly)\b"
        ]
        self.highlighting_rules.extend(
            (QRegularExpression(pattern), type_format) for pattern in types
        )

        # Constants/Special values
        const_format = QTextCharFormat()
        const_format.setForeground(QColor("#c586c0"))  # VSCode Magenta
        consts = [r"\b(true|false|null|undefined)\b"]
        self.highlighting_rules.extend(
            (QRegularExpression(pattern), const_format) for pattern in consts
        )

        # Decorators
        decorator_format = QTextCharFormat()
        decorator_format.setForeground(QColor("#dcdcaa"))
        self.highlighting_rules.append(
            (QRegularExpression(r"@[A-Za-z0-9_.]+"), decorator_format)
        )

        # Numbers
        number_format = QTextCharFormat()
        number_format.setForeground(QColor("#b5cea8"))
        self.highlighting_rules.append(
            (
                QRegularExpression(r"\b[0-9]+(\.[0-9]+)?(e[+-]?[0-9]+)?\b"),
                number_format,
            )
        )

        # Strings
        string_format = QTextCharFormat()
        string_format.setForeground(QColor("#ce9178"))
        self.highlighting_rules.append(
            (QRegularExpression(r"`(?:[^`\\]|\\.)*`"), string_format)
        )
        self.highlighting_rules.append(
            (QRegularExpression(r"'(?:[^'\\]|\\.)*'"), string_format)
        )
        self.highlighting_rules.append(
            (QRegularExpression(r'"(?:[^"\\]|\\.)*"'), string_format)
        )

        # Single-line comment
        self.single_line_comment_format = QTextCharFormat()
        self.single_line_comment_format.setForeground(QColor("#6a9955"))
        self.single_line_comment_format.setFontItalic(True)
        self.highlighting_rules.append(
            (QRegularExpression(r"//[^\n]*"), self.single_line_comment_format)
        )

        # JSX/TSX Tags
        jsx_tag_punct_format = QTextCharFormat()
        jsx_tag_punct_format.setForeground(QColor("#808080"))
        self.highlighting_rules.append(
            (QRegularExpression(r"</?"), jsx_tag_punct_format)
        )
        self.highlighting_rules.append(
            (QRegularExpression(r"/?>"), jsx_tag_punct_format)
        )

        jsx_component_format = QTextCharFormat()
        jsx_component_format.setForeground(QColor("#4ec9b0"))  # Teal for components
        self.highlighting_rules.append(
            (QRegularExpression(r"\b[A-Z][A-Za-z0-9_.-]*"), jsx_component_format)
        )

        jsx_prop_format = QTextCharFormat()
        jsx_prop_format.setForeground(QColor("#9cdcfe"))  # Light blue for props
        self.highlighting_rules.append(
            (QRegularExpression(r"\b([a-z][a-zA-Z0-9_]*)(?=\s*=)"), jsx_prop_format)
        )

        # Multi-line comment
        self.multi_line_comment_format = QTextCharFormat()
        self.multi_line_comment_format.setForeground(QColor("#6a9955"))
        self.multi_line_comment_format.setFontItalic(True)

        self.comment_start_expression = QRegularExpression(r"/\*")
        self.comment_end_expression = QRegularExpression(r"\*/")

    def highlightBlock(self, text: str) -> None:
        # Apply all stateless rules
        for pattern, format_ in self.highlighting_rules:
            iterator = pattern.globalMatch(text)
            while iterator.hasNext():
                match = iterator.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), format_)

        # Handle stateful multi-line comments
        self.setCurrentBlockState(0)

        startIndex = 0
        if self.previousBlockState() != 1:
            match = self.comment_start_expression.match(text)
            startIndex = match.capturedStart()
        else:
            startIndex = 0

        while startIndex >= 0:
            match = self.comment_end_expression.match(text, startIndex)
            endIndex = match.capturedStart()
            commentLength = 0
            if endIndex == -1:
                self.setCurrentBlockState(1)
                commentLength = len(text) - startIndex
            else:
                commentLength = endIndex - startIndex + match.capturedLength()

            self.setFormat(startIndex, commentLength, self.multi_line_comment_format)
            match = self.comment_start_expression.match(
                text, startIndex + commentLength
            )
            startIndex = match.capturedStart()


class PythonHighlighter(QSyntaxHighlighter):
    """A basic, single-pass syntax highlighter for Python."""

    def __init__(self, parent: QTextDocument):
        super().__init__(parent)

        self.highlighting_rules = []

        # Keywords
        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor("#569cd6"))  # VSCode Blue
        keywords = [
            r"\b(and|as|assert|break|class|continue|def|del|elif|else|except|"
            r"finally|for|from|global|if|import|in|is|lambda|nonlocal|not|"
            r"or|pass|raise|return|try|while|with|yield)\b"
        ]
        self.highlighting_rules.extend(
            (QRegularExpression(pattern), keyword_format) for pattern in keywords
        )

        # Special keywords like self, True, False, None
        special_keyword_format = QTextCharFormat()
        special_keyword_format.setForeground(QColor("#c586c0"))  # VSCode Magenta
        special_keywords = [r"\b(self|True|False|None)\b"]
        self.highlighting_rules.extend(
            (QRegularExpression(pattern), special_keyword_format)
            for pattern in special_keywords
        )

        # Decorators
        decorator_format = QTextCharFormat()
        decorator_format.setForeground(QColor("#dcdcaa"))  # VSCode Yellow-ish
        self.highlighting_rules.append(
            (QRegularExpression(r"@[A-Za-z0-9_.]+"), decorator_format)
        )

        # Comments
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor("#6a9955"))  # VSCode Green
        comment_format.setFontItalic(True)
        self.highlighting_rules.append(
            (QRegularExpression(r"#[^\n]*"), comment_format)
        )

        # Numbers
        number_format = QTextCharFormat()
        number_format.setForeground(QColor("#b5cea8"))  # VSCode Light green/blue
        self.highlighting_rules.append(
            (QRegularExpression(r"\b[0-9]+(\.[0-9]+)?\b"), number_format)
        )

        # Strings (simple, doesn't handle escaped quotes well but good enough)
        string_format = QTextCharFormat()
        string_format.setForeground(QColor("#ce9178"))  # VSCode Orange
        # Order matters: check for multiline first
        self.highlighting_rules.append(
            (QRegularExpression(r'"""(.*?)"""'), string_format)
        )
        self.highlighting_rules.append(
            (QRegularExpression(r"'''(.*?)'''"), string_format)
        )
        self.highlighting_rules.append(
            (QRegularExpression(r'"(.*?)"'), string_format)
        )
        self.highlighting_rules.append(
            (QRegularExpression(r"'(.*?)'"), string_format)
        )

    def highlightBlock(self, text: str) -> None:
        """Highlights a block of text."""
        for pattern, format_ in self.highlighting_rules:
            iterator = pattern.globalMatch(text)
            while iterator.hasNext():
                match = iterator.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), format_)
