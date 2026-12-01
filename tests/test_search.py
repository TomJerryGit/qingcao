# -*- coding: utf-8 -*-
"""搜索引擎测试"""

import os
import sys
import unittest


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


class TestSearchOptions(unittest.TestCase):
    def test_build_pattern_escape(self):
        from core.search import SearchOptions

        opts = SearchOptions(pattern="a.b", escape_pattern=True)
        self.assertIn(r"\.", opts.build_pattern())

    def test_build_pattern_whole_word(self):
        from core.search import SearchOptions

        opts = SearchOptions(pattern="test", whole_word=True)
        self.assertIn(r"\b", opts.build_pattern())


class TestSearchEngine(unittest.TestCase):
    def test_simple_search(self):
        from core.content_provider import MemoryProvider
        from core.search import SearchEngine, SearchOptions

        provider = MemoryProvider()
        provider.open(initial_text="hello world\nhello again\n")

        opts = SearchOptions(pattern="hello")
        engine = SearchEngine(provider, opts)
        result = engine.search()

        self.assertEqual(result.count, 2)


class TestQuickSearch(unittest.TestCase):
    def test_quick_search(self):
        from core.content_provider import MemoryProvider
        from core.search import quick_search

        provider = MemoryProvider()
        provider.open(initial_text="test test test")

        result = quick_search(provider, "test")
        self.assertGreaterEqual(result.count, 1)


def test_cancel_resets_searching_state(qapp):
    """取消后必须复位 _searching，否则立刻再搜会报“搜索进行中”（审计 4-6）"""
    import threading
    import time

    from core.search_engine import FileSearcher

    searcher = FileSearcher()
    searcher._searching = True
    started = threading.Event()

    def _worker():
        started.set()
        searcher._cancel_event.wait(5)

    searcher._worker = threading.Thread(target=_worker, daemon=True)
    searcher._worker.start()
    assert started.wait(1.0)

    t0 = time.time()
    searcher.cancel()
    assert time.time() - t0 < 1.5, "cancel() 应等待 worker 退出"
    assert searcher._searching is False


if __name__ == "__main__":
    unittest.main(verbosity=2)
