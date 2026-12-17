"""
Tests for third-party compatibility patches in better_dnf.compat.
"""

from unittest.mock import MagicMock, patch

from prompt_toolkit.filters import Always
from prompt_toolkit.layout.controls import BufferControl
from prompt_toolkit.shortcuts.prompt import PromptSession

from better_dnf import compat


class TestQuestionaryCompat:
    """Tests for questionary prompt_toolkit compatibility."""

    def test_patch_questionary_idempotent(self):
        """Calling patch_questionary multiple times should be safe and idempotent."""
        compat.patch_questionary()
        first_patched = compat._questionary_patched
        assert first_patched is True

        # Call again
        compat.patch_questionary()
        assert compat._questionary_patched is True

    def test_safe_fix_finds_default_buffer(self):
        """The safe fix should find DEFAULT_BUFFER and apply attributes."""
        import questionary.prompts.common as qc

        # Force re-patching for test
        compat._questionary_patched = False
        compat.patch_questionary()

        ps = PromptSession(reserve_space_for_menu=0)
        # Calling the patched fix function directly
        qc._fix_unecessary_blank_lines(ps)

        # Verify that the default buffer window received the filters
        default_win = next(
            win
            for win in ps.layout.find_all_windows()
            if isinstance(win.content, BufferControl)
            and getattr(win.content.buffer, "name", "") == "DEFAULT_BUFFER"
        )
        assert isinstance(default_win.dont_extend_height, Always)
        assert isinstance(default_win.always_hide_cursor, Always)

    def test_safe_fix_never_raises_on_traversal_error(self):
        """A layout that raises during traversal must not crash the menu."""
        import questionary.prompts.common as qc

        compat._questionary_patched = False
        compat.patch_questionary()

        mock_ps = MagicMock()
        mock_ps.layout.find_all_windows.side_effect = Exception("boom")
        # Should not raise: a menu without the cosmetic fix beats no menu.
        qc._fix_unecessary_blank_lines(mock_ps)

    def test_safe_fix_no_default_buffer_no_raise(self):
        """No DEFAULT_BUFFER window (upstream StopIteration case): no raise."""
        import questionary.prompts.common as qc

        compat._questionary_patched = False
        compat.patch_questionary()

        mock_ps = MagicMock()
        mock_ps.layout.find_all_windows.return_value = []
        qc._fix_unecessary_blank_lines(mock_ps)

    def test_patch_handles_import_error(self):
        """If questionary is not importable, patch_questionary exits silently."""
        with patch.dict("sys.modules", {"questionary.prompts.common": None}):
            compat._questionary_patched = False
            # Should not raise
            compat.patch_questionary()

    def test_questionary_select_instantiation(self):
        """Creating a questionary.select prompt should not crash with VSplit error."""
        import questionary

        compat.patch_questionary()

        choices = [
            questionary.Choice(
                title="Option A",
                value="a",
                description="First description",
            ),
            questionary.Choice(
                title="Option B",
                value="b",
                description="Second description",
            ),
        ]

        # Instantiating the select question creates the inquirer layout and runs _fix_unecessary_blank_lines
        q = questionary.select("Choose:", choices=choices)
        assert q is not None
