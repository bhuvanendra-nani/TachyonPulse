# TachyonPulse

## Async Profiler

TachyonPulse includes an asynchronous task profiler that analyzes asyncio task execution, lifecycle, performance, failures, retries, cancellations, and dependencies.

### Async Dependency Readiness & Blocked Task Analysis

The AsyncAnalyzer evaluates task dependencies and identifies whether dependent tasks are ready to execute.

| Status | Description |
|---|---|
| Ready | All dependencies have completed successfully. |
| Waiting | At least one dependency is running, waiting, or has an unrecognized status. |
| Blocked | At least one dependency has failed or been cancelled. |
| Missing | At least one dependency ID cannot be found. |

### New report fields

- dependency_readiness_counts: Counts of ready, waiting, blocked, and missing tasks.
- dependency_readiness_details: Individual task dependency statuses and readiness classifications.

Missing dependencies take priority over blocked dependencies.

### Testing

Run: `python -m pytest backend\tests -q`
