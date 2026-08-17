from etl_lineage.lexer import compute_depths, mask_literals, split_statements, strip_comments


class TestStripComments:
    def test_line_comment_blanked(self):
        assert strip_comments("SELECT 1 -- hidden\nFROM t") == "SELECT 1          \nFROM t"

    def test_block_comment_blanked_preserving_newlines(self):
        out = strip_comments("A /* x\ny */ B")
        assert out == "A     \n     B"
        assert len(out) == len("A /* x\ny */ B")

    def test_no_comments_unchanged(self):
        assert strip_comments("SELECT * FROM t") == "SELECT * FROM t"


class TestMaskLiterals:
    def test_single_quotes_masked_same_length(self):
        out = mask_literals("WHERE x = 'FROM b'")
        assert out == "WHERE x = 'xxxxxx'"
        assert len(out) == len("WHERE x = 'FROM b'")

    def test_double_quotes_masked(self):
        assert mask_literals('"My Table"') == '"xxxxxxxx"'

    def test_unterminated_literal_does_not_crash(self):
        assert mask_literals("x = 'oops") == "x = 'xxxx"


class TestComputeDepths:
    def test_depths(self):
        assert compute_depths("a(b)c") == [0, 0, 1, 1, 0, 0]


class TestSplitStatements:
    def test_splits_on_top_level_semicolon(self):
        parts = split_statements("SELECT 1; SELECT 2")
        assert parts == ["SELECT 1", "SELECT 2"]

    def test_semicolon_in_literal_not_split(self):
        parts = split_statements("SELECT 'a;b' FROM t; SELECT 2")
        assert len(parts) == 2
        assert parts[0] == "SELECT 'a;b' FROM t"

    def test_trailing_semicolon_no_empty_statement(self):
        assert split_statements("SELECT 1;") == ["SELECT 1"]

    def test_empty_text(self):
        assert split_statements("   ") == []
