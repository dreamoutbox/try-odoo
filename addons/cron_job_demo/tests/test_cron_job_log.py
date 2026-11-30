from odoo.tests.common import TransactionCase, new_test_user

from ..models.cron_job_status import CronJobStatus
from ..models.cron_job_type import CronJobType
from ..models.cron_trigger_source import CronTriggerSource


class TestCronJobLog(TransactionCase):
    """Tests for cron_job_demo scheduled actions, cleanup logic, and menu visibility."""

    def test_heartbeat_cron_creates_log_entry(self) -> None:
        """Verify _cron_record_heartbeat creates a scheduled heartbeat success log."""
        log = self.env["cron.job.log"]._cron_record_heartbeat()

        self.assertEqual(log.job_type, CronJobType.HEARTBEAT.value)
        self.assertEqual(log.trigger_source, CronTriggerSource.SCHEDULED.value)
        self.assertEqual(log.status, CronJobStatus.SUCCESS.value)
        self.assertEqual(log.items_processed, 1)

    def test_cleanup_cron_keeps_only_latest_heartbeat_logs(self) -> None:
        """Verify _cron_cleanup_old_logs removes stale heartbeat logs beyond retention."""
        log_model = self.env["cron.job.log"]
        log_model.search([]).unlink()

        for _ in range(5):
            log_model._cron_record_heartbeat()

        cleanup_log = log_model._cron_cleanup_old_logs(keep_latest=2)

        remaining_heartbeats = log_model.search(
            [("job_type", "=", CronJobType.HEARTBEAT.value)]
        )
        self.assertEqual(len(remaining_heartbeats), 2)
        self.assertEqual(cleanup_log.job_type, CronJobType.CLEANUP.value)
        self.assertEqual(cleanup_log.items_processed, 3)

    def test_ir_cron_records_are_registered_and_triggerable(self) -> None:
        """Verify XML ir.cron records exist and can be triggered directly."""
        heartbeat_cron = self.env.ref("cron_job_demo.ir_cron_demo_heartbeat")
        cleanup_cron = self.env.ref("cron_job_demo.ir_cron_demo_cleanup")

        self.assertTrue(heartbeat_cron.active)
        self.assertEqual(heartbeat_cron.interval_number, 1)
        self.assertEqual(heartbeat_cron.interval_type, "minutes")

        self.assertTrue(cleanup_cron.active)
        self.assertEqual(cleanup_cron.interval_number, 1)
        self.assertEqual(cleanup_cron.interval_type, "hours")

        before_count = self.env["cron.job.log"].search_count([])
        heartbeat_cron.ir_actions_server_id.run()
        after_count = self.env["cron.job.log"].search_count([])
        self.assertEqual(after_count, before_count + 1)

    def test_cron_menu_visible_to_internal_user(self) -> None:
        """Verify the standalone Cron Jobs app menu is visible to normal internal users."""
        user = new_test_user(
            self.env,
            login="cron_demo_internal_user",
            groups="base.group_user",
        )
        root_menu = self.env.ref("cron_job_demo.menu_cron_job_demo_root")
        logs_menu = self.env.ref("cron_job_demo.menu_cron_job_logs")

        visible_ids = self.env["ir.ui.menu"].with_user(user)._visible_menu_ids()
        self.assertIn(root_menu.id, visible_ids)
        self.assertIn(logs_menu.id, visible_ids)

    def test_refresh_action_returns_soft_reload(self) -> None:
        """Verify the Refresh button triggers a soft_reload client action."""
        action = self.env["cron.job.log"].action_refresh_logs()
        self.assertEqual(action, {"type": "ir.actions.client", "tag": "soft_reload"})
