import ctypes
from pathlib import Path

from .compute_workload import ComputeWorkload

DEFAULT_LIB_PATH = Path("/usr/local/lib/libodoo_rust_compute.so")
MODULUS = 1_000_000_007


class RustComputeBridge:
    """ctypes FFI bridge to libodoo_rust_compute.so plus Python baselines."""

    def __init__(self, lib_path: Path = DEFAULT_LIB_PATH) -> None:
        """Load the compiled Rust cdylib and bind C-ABI signatures.

        Parameters:
            lib_path (Path): Filesystem path to libodoo_rust_compute.so.

        Example:
            bridge = RustComputeBridge()
            primes = bridge.run_rust(ComputeWorkload.COUNT_PRIMES, 100_000)
        """
        self._lib = ctypes.CDLL(str(lib_path))

        self._lib.count_primes.argtypes = [ctypes.c_uint64]
        self._lib.count_primes.restype = ctypes.c_uint64

        self._lib.sum_of_squares_mod.argtypes = [ctypes.c_uint64]
        self._lib.sum_of_squares_mod.restype = ctypes.c_uint64

    def run_rust(self, workload: ComputeWorkload, limit: int) -> int:
        """Execute the selected workload inside the compiled Rust library via FFI.

        Parameters:
            workload (ComputeWorkload): Algorithm to run.
            limit (int): Upper bound input passed as uint64.

        Returns:
            int: Computed result from Rust.

        Example:
            bridge.run_rust(ComputeWorkload.COUNT_PRIMES, 10)  # 4
        """
        if workload == ComputeWorkload.COUNT_PRIMES:
            return int(self._lib.count_primes(limit))
        return int(self._lib.sum_of_squares_mod(limit))

    @staticmethod
    def run_python(workload: ComputeWorkload, limit: int) -> int:
        """Execute the same algorithm in pure Python for timing comparison.

        Parameters:
            workload (ComputeWorkload): Algorithm to run.
            limit (int): Upper bound input.

        Returns:
            int: Computed result from Python.

        Example:
            RustComputeBridge.run_python(ComputeWorkload.COUNT_PRIMES, 10)  # 4
        """
        if workload == ComputeWorkload.COUNT_PRIMES:
            return _count_primes_python(limit)
        return _sum_of_squares_mod_python(limit)


def _count_primes_python(limit: int) -> int:
    """Pure-Python Sieve of Eratosthenes matching the Rust implementation.

    Parameters:
        limit (int): Inclusive upper bound.

    Returns:
        int: Count of prime numbers <= limit.

    Example:
        _count_primes_python(10)  # 4
    """
    if limit < 2:
        return 0
    is_prime = bytearray(b"\x01") * (limit + 1)
    is_prime[0] = 0
    is_prime[1] = 0
    p = 2
    while p * p <= limit:
        if is_prime[p]:
            for multiple in range(p * p, limit + 1, p):
                is_prime[multiple] = 0
        p += 1
    return sum(is_prime)


def _sum_of_squares_mod_python(limit: int) -> int:
    """Pure-Python modular sum of squares matching the Rust implementation.

    Parameters:
        limit (int): Inclusive upper bound.

    Returns:
        int: Sum of (i * i) mod 1_000_000_007 for i in 1..=limit.

    Example:
        _sum_of_squares_mod_python(3)  # 14
    """
    acc = 0
    for i in range(1, limit + 1):
        sq = (i % MODULUS) * (i % MODULUS) % MODULUS
        acc = (acc + sq) % MODULUS
    return acc
