import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from blackwall_theme.emit import newtab
from blackwall_theme.palette import load
from blackwall_theme.tokens import build


def test_what_a_site_calls_itself_stays_text_and_only_links_are_links():
    page = newtab.page(build(load()), "paper.jpg", [
        ("https://a.example/?q=\"><script>x</script>", "<img src=x onerror=y>", b""), ("javascript:alert(1)", "bad", b"")])
    assert "<script>x" not in page and "<img src=x" not in page and "javascript:" not in page
    assert page.count("<script>") == 1 and "default-src 'none'" in page
    assert 'url("paper.jpg")' in page


def test_no_sites_means_no_empty_card():
    assert "<nav></nav>" in newtab.page(build(load()))


def test_a_site_is_called_by_its_name():
    from importlib.machinery import SourceFileLoader
    short = SourceFileLoader("nt", str(Path(__file__).resolve().parents[2] / "scripts/blackwall-newtab")).load_module().short
    assert short("https://claude.ai/code", "New session") == "Claude"
    assert short("https://mail.google.com/mail/u/0", "Inbox (416) - a@b.c - Gmail") == "Gmail"
    assert short("https://github.com/x", "GitHub") == "GitHub" and short("https://dash.cloudflare.com/", "Home | x") == "Cloudflare"
    assert short("https://www.bbc.co.uk/", "Home") == "Bbc"
