import asyncio
from time import perf_counter

from app.services.probe import simulate_device_probe


async def main() -> None:
    device_ids = ["RTR-101", "SW-102", "SRV-103"]

    started = perf_counter()
    sequential = [await simulate_device_probe(device_id) for device_id in device_ids]
    sequential_elapsed = perf_counter() - started

    started = perf_counter()
    concurrent = await asyncio.gather(*(simulate_device_probe(device_id) for device_id in device_ids))
    concurrent_elapsed = perf_counter() - started

    print(f"Sequential ({sequential_elapsed:.3f}s): {sequential}")
    print(f"Concurrent ({concurrent_elapsed:.3f}s): {concurrent}")


if __name__ == "__main__":
    asyncio.run(main())