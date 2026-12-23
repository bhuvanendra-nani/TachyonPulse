
import time

import pytest

from app.profiler.function_profiler import FunctionProfiler


def sample_function():
    time.sleep(0.02)
    return sum(range(100))


def test_function_profiler_lifecycle():
    profiler = FunctionProfiler()

    profiler.start_profiling(
        901,
        {"slow_function_threshold_ms": 1}
    )

    sample_function()
    profiler.stop_profiling(901)

    result = profiler.get_results(901)

    assert result["session_id"] == 901
    assert result["profiler_type"] == "function"
    assert result["status"] == "completed"

    metrics = result["metrics"]

    assert metrics["total_functions"] > 0
    assert metrics["total_calls"] > 0
    assert metrics["slow_function_count"] > 0

    names = [
        function["function_name"]
        for function in metrics["functions"]
    ]

    assert "sample_function" in names


def test_function_profiler_rejects_duplicate_session():
    profiler = FunctionProfiler()

    profiler.start_profiling(902, {})

    with pytest.raises(ValueError):
        profiler.start_profiling(902, {})

    profiler.stop_profiling(902)


def test_function_profiler_rejects_unknown_session():
    profiler = FunctionProfiler()

    with pytest.raises(KeyError):
        profiler.stop_profiling(999)

    with pytest.raises(KeyError):
        profiler.get_results(999)


def test_function_profiler_rejects_non_integer_session_id():
    profiler = FunctionProfiler()

    with pytest.raises(TypeError):
        profiler.start_profiling("903", {})
