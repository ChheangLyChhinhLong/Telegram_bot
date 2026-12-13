import asyncio
from types import SimpleNamespace

import httpx

from app.store import Store


class RetryableBuilder:
    def __init__(self) -> None:
        self.calls = 0

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, *_args, **_kwargs):
        return self

    def maybe_single(self, *_args, **_kwargs):
        return self

    async def execute(self):
        self.calls += 1
        if self.calls == 1:
            raise httpx.ReadTimeout("simulated timeout")
        return SimpleNamespace(data={"language": "en"})


class RetryableClient:
    def table(self, _name):
        return RetryableBuilder()


def test_store_retries_transient_supabase_timeouts():
    async def run_test():
        store = Store(RetryableClient())
        assert await store.user_language(42) == "en"

    asyncio.run(run_test())


class EmptyBuilder:
    def select(self, *_args, **_kwargs):
        return self

    def eq(self, *_args, **_kwargs):
        return self

    def maybe_single(self, *_args, **_kwargs):
        return self

    async def execute(self):
        return None


class EmptyClient:
    def table(self, _name):
        return EmptyBuilder()


def test_store_user_language_handles_empty_supabase_response():
    async def run_test():
        store = Store(EmptyClient())
        assert await store.user_language(42) is None

    asyncio.run(run_test())


class MutationBuilder:
    def __init__(self) -> None:
        self.calls = 0

    def update(self, *_args, **_kwargs):
        return self

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, *_args, **_kwargs):
        return self

    async def execute(self):
        self.calls += 1
        raise httpx.ReadTimeout("simulated mutation timeout")


class MutationClient:
    def __init__(self) -> None:
        self.builder = MutationBuilder()

    def table(self, _name):
        return self.builder


def test_store_does_not_retry_mutating_supabase_requests():
    async def run_test():
        client = MutationClient()
        store = Store(client)
        try:
            await (
                store.client.table("users")
                .update({"language": "en"})
                .eq("telegram_id", 42)
                .select("telegram_id")
                .execute()
            )
        except httpx.ReadTimeout:
            pass
        else:
            raise AssertionError("Expected the mutation timeout")
        assert client.builder.calls == 1

    asyncio.run(run_test())
