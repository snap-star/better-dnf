"""
Compatibility patches for third-party dependencies.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from prompt_toolkit.shortcuts.prompt import PromptSession

_questionary_patched: bool = False


def patch_questionary() -> None:
    """
    Patch questionary._fix_unecessary_blank_lines for prompt_toolkit >= 3.0.51.

    In questionary <= 2.1.0, _fix_unecessary_blank_lines accesses internal layout
    containers assuming a fixed index structure:
        default_container.get_children()[0].content.get_children()[1].content
    In prompt_toolkit >= 3.0.51, Frame was introduced to PromptSession, making the
    child a VSplit instead of a Window or ConditionalContainer, raising:
        AttributeError: 'VSplit' object has no attribute 'content'

    In questionary 2.1.1 the upstream fix uses
    ``next(win for win in ... if ... DEFAULT_BUFFER)`` *without* a default, so it
    raises ``StopIteration`` whenever no DEFAULT_BUFFER window is present.

    Either way the exception escapes prompt construction and the user never
    sees the menu.  This replacement therefore must NEVER raise: it locates the
    default buffer window when one exists and silently does nothing otherwise
    (the only consequence is cosmetic blank lines).  A menu with extra blank
    lines is always better than no menu at all.

    The patch is applied once from ``better_dnf/__init__.py`` -- importing any
    ``better_dnf`` submodule runs the package initialiser first, so every CLI
    entry point (console script, ``python -m better_dnf.cli``) is covered.
    """
    global _questionary_patched
    if _questionary_patched:
        return

    try:
        import questionary.prompts.common as qc
        from prompt_toolkit.filters import Always
        from prompt_toolkit.layout.controls import BufferControl
    except Exception:  # noqa: BLE001 - broken questionary must not break import
        return

    if getattr(qc, "_fix_unecessary_blank_lines", None) is None:
        return

    def _safe_fix_unecessary_blank_lines(ps: PromptSession) -> None:
        try:
            for win in ps.layout.find_all_windows():
                content = getattr(win, "content", None)
                if (
                    isinstance(content, BufferControl)
                    and getattr(getattr(content, "buffer", None), "name", "")
                    == "DEFAULT_BUFFER"
                ):
                    win.dont_extend_height = Always()
                    win.always_hide_cursor = Always()
                    return
        except Exception:  # noqa: BLE001 - cosmetic fix must never break menu
            return

    qc._fix_unecessary_blank_lines = _safe_fix_unecessary_blank_lines
    _questionary_patched = True
