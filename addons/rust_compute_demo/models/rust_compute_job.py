import time

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .compute_workload import ComputeWorkload
from .rust_ffi_bridge import RustComputeBridge

MIN_LIMIT = 1
MAX_LIMIT = 10_000_000
DEFAULT_LIMIT = 500_000
MS_PER_SECOND = 1000.0

_BRIDGE: RustComputeBridge | None = None


def _get_bridge() -> RustComputeBridge:
    """Lazily load and reuse the shared Rust FFI bridge instance.

    Returns:
        RustComputeBridge: Loaded ctypes wrapper for libodoo_rust_compute.so.

    Example:
        bridge = _get_bridge()
    """
    global _BRIDGE
    if _BRIDGE is None:
        _BRIDGE = RustComputeBridge()
    return _BRIDGE


class RustComputeJob(models.Model):
    """Runs heavy compute workloads in Rust via FFI and benchmarks against Python."""

    _name = "rust.compute.job"
    _description = "Rust FFI Compute Job"
    _order = "create_date desc, id desc"

    name = fields.Char(string="Job Name", required=True, default="Prime Benchmark")
    workload = fields.Selection(
        selection=ComputeWorkload.selection(),
        string="Workload",
        default=ComputeWorkload.COUNT_PRIMES.value,
        required=True,
    )
    limit = fields.Integer(
        string="Input Limit (N)",
        default=DEFAULT_LIMIT,
        required=True,
    )
    rust_result = fields.Char(string="Rust Result", readonly=True)
    rust_duration_ms = fields.Float(
        string="Rust Time (ms)",
        digits=(12, 3),
        readonly=True,
    )
    python_result = fields.Char(string="Python Result", readonly=True)
    python_duration_ms = fields.Float(
        string="Python Time (ms)",
        digits=(12, 3),
        readonly=True,
    )
    speedup_label = fields.Char(string="Speedup", readonly=True)
    results_match = fields.Boolean(string="Results Match", readonly=True)

    @api.constrains("limit")
    def _check_limit(self) -> None:
        """Keep input N within safe memory and request-time bounds.

        Parameters:
            self (RustComputeJob): Recordset of jobs being validated.

        Raises:
            ValidationError: If limit is outside [MIN_LIMIT, MAX_LIMIT].

        Example:
            env["rust.compute.job"].create({"name": "Bad", "limit": 0})
        """
        for record in self:
            if not (MIN_LIMIT <= record.limit <= MAX_LIMIT):
                raise ValidationError(
                    _("Input limit must be between %(min)s and %(max)s.")
                    % {"min": MIN_LIMIT, "max": MAX_LIMIT}
                )

    def action_run_rust(self) -> None:
        """Execute the selected workload in Rust via ctypes FFI.

        Parameters:
            self (RustComputeJob): Recordset of jobs to execute.

        Example:
            job.action_run_rust()
        """
        bridge = _get_bridge()
        for record in self:
            workload = ComputeWorkload(record.workload)
            start = time.perf_counter()
            result = bridge.run_rust(workload, record.limit)
            elapsed_ms = (time.perf_counter() - start) * MS_PER_SECOND
            record.write({
                "rust_result": str(result),
                "rust_duration_ms": elapsed_ms,
            })

    def action_run_benchmark(self) -> None:
        """Run both Rust (FFI) and pure Python implementations and compare speed.

        Parameters:
            self (RustComputeJob): Recordset of jobs to benchmark.

        Example:
            job.action_run_benchmark()
        """
        bridge = _get_bridge()
        for record in self:
            workload = ComputeWorkload(record.workload)

            rust_start = time.perf_counter()
            rust_value = bridge.run_rust(workload, record.limit)
            rust_ms = (time.perf_counter() - rust_start) * MS_PER_SECOND

            py_start = time.perf_counter()
            py_value = bridge.run_python(workload, record.limit)
            py_ms = (time.perf_counter() - py_start) * MS_PER_SECOND

            speedup = (py_ms / rust_ms) if rust_ms > 0 else 0.0
            record.write({
                "rust_result": str(rust_value),
                "rust_duration_ms": rust_ms,
                "python_result": str(py_value),
                "python_duration_ms": py_ms,
                "speedup_label": f"{speedup:.1f}x faster",
                "results_match": rust_value == py_value,
            })
