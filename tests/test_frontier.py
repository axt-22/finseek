import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crawler.frontier import URLFrontier

ALLOWED = ["reuters.com", "cnbc.com"]


def test_add_url_respects_domain_restriction():
    f = URLFrontier(ALLOWED)
    assert f.add_url("https://www.reuters.com/a") is True
    assert f.add_url("https://www.bloomberg.com/a") is False
    assert f.size() == 1


def test_add_url_dedupes():
    f = URLFrontier(ALLOWED)
    assert f.add_url("https://www.reuters.com/a") is True
    assert f.add_url("https://www.reuters.com/a") is False
    assert f.size() == 1


def test_bfs_ordering():
    f = URLFrontier(ALLOWED)
    f.add_url("https://www.reuters.com/1")
    f.add_url("https://www.reuters.com/2")
    f.add_url("https://www.reuters.com/3")
    assert f.get_url() == "https://www.reuters.com/1"
    assert f.get_url() == "https://www.reuters.com/2"
    assert f.get_url() == "https://www.reuters.com/3"
    assert f.get_url() is None


def test_subdomain_allowed():
    f = URLFrontier(ALLOWED)
    assert f.add_url("https://finance.reuters.com/a") is True


def test_thread_safety_no_duplicates_under_concurrency():
    f = URLFrontier(ALLOWED)
    url = "https://www.reuters.com/same-url"

    results = []

    def worker():
        results.append(f.add_url(url))

    threads = [threading.Thread(target=worker) for _ in range(50)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sum(results) == 1  # only one thread should have succeeded
    assert f.size() == 1
