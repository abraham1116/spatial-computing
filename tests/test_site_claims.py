"""Numbers the site prints must match reality: a stale count was shipped twice."""
import re
import subprocess
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


def test_site_test_count_matches_the_collected_total():
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "tests"],
                         capture_output=True, text=True, cwd=SITE.parent).stdout
    collected = int(re.search(r"(\d+) tests? collected", out).group(1))
    sys.path.insert(0, str(SITE))
    try:
        import scaffold
    finally:
        sys.path.remove(str(SITE))
    assert scaffold.TEST_COUNT == collected, f"site/scaffold.py says {scaffold.TEST_COUNT}, pytest collects {collected}: update TEST_COUNT"


def test_docs_index_has_no_hardcoded_version_or_count():
    for f in ("content_en.py", "content_fr.py"):
        src = (SITE / f).read_text()
        assert "@@V@@" in src and "@@N@@" in src, f"{f}: status callout must use the placeholders"
        assert not re.search(r"Version 0\.\d+\.\d+\.", src), f"{f}: hardcoded version in the status callout"


def test_public_site_pages_do_not_present_removed_engines_as_current():
    """The quantum, scientific, simulation and holographic engines were removed in 0.23.0; a French landing line still
    advertised 'le quantique' afterwards. content_en/content_fr may mention the removal as history; nothing else may."""
    for f in ("landing_new.py", "pages_new.py", "pages_console.py", "pages_trust.py"):
        src = (SITE / f).read_text().lower()
        for word in ("quantum", "quantique", "spatial q", "holograph"):
            assert word not in src, f"{f} mentions {word!r}"


def test_every_relative_link_in_the_built_site_resolves():
    broken = []
    for p in SITE.rglob("*.html"):
        for h in re.findall(r'href="([^"#?]+)', p.read_text()):
            if h.startswith(("http", "mailto:", "//")):
                continue
            if not (p.parent / h).resolve().exists():
                broken.append((str(p.relative_to(SITE)), h))
    assert not broken, broken[:10]
