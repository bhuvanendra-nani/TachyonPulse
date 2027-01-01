from backend.app.profiler.async_profiler import (
    AsyncAnalyzer,
    AsyncCollector,
    TaskTracker,
)


def test_public_profiler_imports():
    tracker = TaskTracker()
    collector = AsyncCollector(tracker)
    analyzer = AsyncAnalyzer(tracker)

    assert collector.tracker is tracker
    assert analyzer.tracker is tracker


def test_public_profiler_classes():
    assert TaskTracker.__name__ == "TaskTracker"
    assert AsyncCollector.__name__ == "AsyncCollector"
    assert AsyncAnalyzer.__name__ == "AsyncAnalyzer"
