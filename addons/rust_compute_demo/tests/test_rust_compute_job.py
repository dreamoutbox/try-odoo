from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged

from ..models.compute_workload import ComputeWorkload
from ..models.rust_compute_job import MAX_LIMIT


@tagged("post_install", "-at_install")
class TestRustComputeJob(TransactionCase):
    """Unit tests verifying Rust FFI calls match Python baselines and menu visibility."""

    def test_count_primes_benchmark_matches_python(self) -> None:
        """Verify Rust FFI and Python produce identical prime counts.

        Parameters:
            self (TestRustComputeJob): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /rust_compute_demo --http-port=8070 --stop-after-init
        """
        job = self.env["rust.compute.job"].create({
            "name": "Primes up to 10k",
            "workload": ComputeWorkload.COUNT_PRIMES.value,
            "limit": 10_000,
        })
        job.action_run_benchmark()

        self.assertEqual(job.rust_result, "1229")
        self.assertEqual(job.python_result, "1229")
        self.assertTrue(job.results_match)
        self.assertGreater(job.rust_duration_ms, 0.0)
        self.assertGreater(job.python_duration_ms, 0.0)
        self.assertTrue(job.speedup_label.endswith("faster"))

    def test_sum_of_squares_matches_python(self) -> None:
        """Verify Rust FFI and Python produce identical modular sums of squares.

        Parameters:
            self (TestRustComputeJob): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /rust_compute_demo --http-port=8070 --stop-after-init
        """
        job = self.env["rust.compute.job"].create({
            "name": "Squares up to 50k",
            "workload": ComputeWorkload.SUM_OF_SQUARES_MOD.value,
            "limit": 50_000,
        })
        job.action_run_benchmark()

        self.assertTrue(job.results_match)
        self.assertEqual(job.rust_result, job.python_result)

    def test_invalid_limit_raises_validation_error(self) -> None:
        """Verify limits outside [MIN_LIMIT, MAX_LIMIT] are rejected.

        Parameters:
            self (TestRustComputeJob): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /rust_compute_demo --http-port=8070 --stop-after-init
        """
        with self.assertRaises(ValidationError):
            self.env["rust.compute.job"].create({
                "name": "Too Large",
                "limit": MAX_LIMIT + 1,
            })

    def test_rust_compute_menu_visible_to_internal_user(self) -> None:
        """Verify Rust Compute root menu is visible in the app switcher.

        Parameters:
            self (TestRustComputeJob): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /rust_compute_demo --http-port=8070 --stop-after-init
        """
        admin_user = self.env.ref("base.user_admin")
        root_menu = self.env.ref("rust_compute_demo.menu_rust_compute_root")
        visible_menus = self.env["ir.ui.menu"].with_user(admin_user)._visible_menu_ids()
        self.assertIn(root_menu.id, visible_menus)
