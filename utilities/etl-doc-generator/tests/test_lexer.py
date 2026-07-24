from etl_doc_generator.lexer import compute_depths, mask, split_top_level, strip_comments


def test_strip_comments_line():
    sql = "SELECT 1 -- this is a comment\nFROM t"
    stripped = strip_comments(sql)
    assert "comment" not in stripped
    assert "SELECT 1" in stripped
    assert "FROM t" in stripped


def test_strip_comments_block_preserves_newlines():
    sql = "SELECT 1 /* block\ncomment */ FROM t"
    stripped = strip_comments(sql)
    assert "block" not in stripped
    assert stripped.count("\n") == sql.count("\n")


def test_mask_preserves_length_and_quotes():
    sql = "WHERE name = 'O''Brien' AND x = 1"
    masked = mask(sql)
    assert len(masked) == len(sql)
    assert masked.startswith("WHERE name = '")


def test_mask_hides_keywords_inside_literals():
    sql = "WHERE status = 'SELECT FROM WHERE'"
    masked = mask(sql)
    assert "SELECT" not in masked
    inner = "SELECT FROM WHERE"
    assert f"'{'x' * len(inner)}'" in masked


def test_compute_depths():
    text = "a(b(c)d)e"
    depths = compute_depths(text)
    assert depths[0] == 0  # 'a'
    assert depths[2] == 1  # 'b'
    assert depths[4] == 2  # 'c'
    assert depths[8] == 0  # 'e'


def test_split_top_level_ignores_commas_in_parens():
    masked = original = "a, f(b, c), d"
    parts = split_top_level(masked, original, r",")
    assert parts == ["a", "f(b, c)", "d"]


def test_split_top_level_and_keyword():
    original = "x = 1 AND y = 2 AND z IN (1, 2, 3)"
    masked = mask(original)
    parts = split_top_level(masked, original, r"\bAND\b")
    assert parts == ["x = 1", "y = 2", "z IN (1, 2, 3)"]
