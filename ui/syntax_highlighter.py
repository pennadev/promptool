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
    if ext.lower() == ".py":
        return PythonHighlighter(document)
    # Add more languages here as needed, e.g. .js, .cpp, etc.
    return None  # No highlighter for this file type


class PythonHighlighter(QSyntaxHighlighter):
    """A basic, single-pass syntax highlighter for Python."""

    def __init__(self, parent: Optional[QTextDocument] = None):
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
