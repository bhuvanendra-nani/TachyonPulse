
from enum import StrEnum


class ProfilerType(StrEnum):
    FUNCTION = "function"
    ASYNC = "async"
    THREAD_RESOURCE = "thread_resource"
