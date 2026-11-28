from enum import Enum


class ComputeWorkload(str, Enum):
    """Heavy compute algorithms implemented in both Rust (FFI) and Python."""

    COUNT_PRIMES = "count_primes"
    SUM_OF_SQUARES_MOD = "sum_of_squares_mod"

    @classmethod
    def selection(cls) -> list[tuple[str, str]]:
        """Return Odoo Selection choices for compute workloads.

        Returns:
            list[tuple[str, str]]: Pairs of (stored_value, display_label).

        Example:
            workload = fields.Selection(selection=ComputeWorkload.selection())
        """
        labels = {
            cls.COUNT_PRIMES: "Count Primes (Sieve of Eratosthenes)",
            cls.SUM_OF_SQUARES_MOD: "Sum of Squares Modulo 1e9+7",
        }
        return [(member.value, labels[member]) for member in cls]
