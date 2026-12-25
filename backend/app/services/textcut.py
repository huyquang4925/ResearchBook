from __future__ import annotations


def cut_text(text: str, limit: int, near: float = 0.5) -> str:
    space = text.rfind(" ", 0, limit)
    return text[:space] if space >= limit * near else text[:limit]
