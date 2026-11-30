import logging

from odoo import api, fields, models

from .cron_job_status import CronJobStatus
from .cron_job_type import CronJobType
from .cron_trigger_source import CronTriggerSource

_logger = logging.getLogger(__name__)

DEFAULT_KEEP_LATEST_LOGS = 50


class CronJobLog(models.Model):
    """Records each execution of the demo scheduled actions (ir.cron)."""

    _name = "cron.job.log"
    _description = "Cron Job Execution Log"
    _order = "executed_at desc, id desc"

    name = fields.Char(string="Job Name", required=True)
    job_type = fields.Selection(
        selection=CronJobType.selection(),
        string="Job Type",
        default=CronJobType.HEARTBEAT.value,
        required=True,
    )
    trigger_source = fields.Selection(
        selection=CronTriggerSource.selection(),
        string="Trigger",
        default=CronTriggerSource.SCHEDULED.value,
        required=True,
    )
    status = fields.Selection(
        selection=CronJobStatus.selection(),
        string="Status",
        default=CronJobStatus.SUCCESS.value,
        required=True,
    )
    executed_at = fields.Datetime(
        string="Executed At",
        default=fields.Datetime.now,
        required=True,
    )
    items_processed = fields.Integer(string="Items Processed", default=0)
    message = fields.Text(string="Message")

    @api.model
    def _cron_record_heartbeat(
        self, trigger_source: str = CronTriggerSource.SCHEDULED.value
    ) -> "CronJobLog":
        """Record a periodic heartbeat log entry (called every minute by ir.cron).

        Parameters:
            self (CronJobLog): Model recordset (empty when called by ir.cron).
            trigger_source (str): Whether triggered by ir.cron or manually.

        Returns:
            CronJobLog: Newly created execution log record.

        Example:
            env["cron.job.log"]._cron_record_heartbeat()
        """
        lastcall = self.env.context.get("lastcall")
        total_logs = self.search_count([])
        message = (
            f"Heartbeat OK. Existing log count: {total_logs}. "
            f"Previous cron lastcall: {lastcall or 'none'}."
        )
        record = self.create(
            {
                "name": "Heartbeat Check",
                "job_type": CronJobType.HEARTBEAT.value,
                "trigger_source": trigger_source,
                "status": CronJobStatus.SUCCESS.value,
                "items_processed": 1,
                "message": message,
            }
        )
        _logger.info("cron_job_demo heartbeat logged (id=%s, trigger=%s)", record.id, trigger_source)
        return record

    @api.model
    def _cron_cleanup_old_logs(
        self,
        keep_latest: int = DEFAULT_KEEP_LATEST_LOGS,
        trigger_source: str = CronTriggerSource.SCHEDULED.value,
    ) -> "CronJobLog":
        """Delete old heartbeat logs beyond the retention limit and log the result.

        Parameters:
            self (CronJobLog): Model recordset (empty when called by ir.cron).
            keep_latest (int): Number of most recent heartbeat logs to retain.
            trigger_source (str): Whether triggered by ir.cron or manually.

        Returns:
            CronJobLog: Newly created cleanup summary log record.

        Example:
            env["cron.job.log"]._cron_cleanup_old_logs(keep_latest=20)
        """
        retention = max(keep_latest, 0)
        heartbeat_logs = self.search(
            [("job_type", "=", CronJobType.HEARTBEAT.value)],
            order="executed_at desc, id desc",
        )
        stale_logs = heartbeat_logs[retention:]
        removed_count = len(stale_logs)
        if stale_logs:
            stale_logs.unlink()

        record = self.create(
            {
                "name": "Log Cleanup",
                "job_type": CronJobType.CLEANUP.value,
                "trigger_source": trigger_source,
                "status": CronJobStatus.SUCCESS.value,
                "items_processed": removed_count,
                "message": f"Removed {removed_count} heartbeat log(s); kept latest {retention}.",
            }
        )
        _logger.info(
            "cron_job_demo cleanup removed %s stale heartbeat log(s) (id=%s)",
            removed_count,
            record.id,
        )
        return record

    def action_run_heartbeat_now(self) -> dict:
        """Manually execute the heartbeat job from a UI button and reload the list.

        Parameters:
            self (CronJobLog): Current recordset from the UI view.

        Returns:
            dict: Odoo client action reloading the view so the new log appears.

        Example:
            env["cron.job.log"].action_run_heartbeat_now()
        """
        self._cron_record_heartbeat(trigger_source=CronTriggerSource.MANUAL.value)
        return {"type": "ir.actions.client", "tag": "reload"}

    def action_run_cleanup_now(self) -> dict:
        """Manually execute the cleanup job from a UI button and reload the list.

        Parameters:
            self (CronJobLog): Current recordset from the UI view.

        Returns:
            dict: Odoo client action reloading the view so the new log appears.

        Example:
            env["cron.job.log"].action_run_cleanup_now()
        """
        self._cron_cleanup_old_logs(
            keep_latest=DEFAULT_KEEP_LATEST_LOGS,
            trigger_source=CronTriggerSource.MANUAL.value,
        )
        return {"type": "ir.actions.client", "tag": "reload"}

    def action_refresh_logs(self) -> dict:
        """Reload the Execution Logs table to display newly scheduled runs.

        Parameters:
            self (CronJobLog): Current recordset from the UI view.

        Returns:
            dict: Odoo client action that refreshes the current list view.

        Example:
            env["cron.job.log"].action_refresh_logs()
        """
        return {"type": "ir.actions.client", "tag": "soft_reload"}
