from odoo_client import OdooClient
from odoo_method import OdooMethod
from odoo_model import OdooModel

TODO_READ_FIELDS = ["id", "name", "description", "priority", "state", "is_done"]
HIGH_PRIORITY = "2"


def run_todo_crud_demo(client: OdooClient) -> None:
    """Demonstrate full CRUD plus a custom action on todo.task via JSON-RPC API.

    Parameters:
        client (OdooClient): Authenticated Odoo JSON-RPC API client.

    Example:
        run_todo_crud_demo(OdooClient(OdooConfig.from_env()))
    """
    print("\n=== 1. Todo App CRUD Demo (todo.task) ===")

    # Create
    task_id = client.create(
        OdooModel.TODO_TASK,
        {
            "name": "External API Demo Task",
            "description": "Created from call_odoo_from_external via /jsonrpc.",
            "priority": HIGH_PRIORITY,
        },
    )
    print(f"[CREATE] Created todo.task id={task_id}")

    # Read
    created_rows = client.read(OdooModel.TODO_TASK, [task_id], TODO_READ_FIELDS)
    print(f"[READ]   Fetched task: {created_rows[0]}")

    # Search & Read
    recent_tasks = client.search_read(
        OdooModel.TODO_TASK,
        domain=[["id", "=", task_id]],
        fields=TODO_READ_FIELDS,
        limit=5,
    )
    print(f"[SEARCH] Matched {len(recent_tasks)} task(s)")

    # Update via write()
    client.write(
        OdooModel.TODO_TASK,
        [task_id],
        {
            "name": "External API Demo Task (Updated)",
            "description": "Updated through POST /jsonrpc (object.execute_kw todo.task.write).",
        },
    )
    print(f"[UPDATE] Updated title and description for task id={task_id}")

    # Call custom model method (action_mark_done)
    client.call(OdooModel.TODO_TASK, OdooMethod.ACTION_MARK_DONE, ids=[task_id])
    updated_rows = client.read(OdooModel.TODO_TASK, [task_id], TODO_READ_FIELDS)
    print(f"[ACTION] After action_mark_done: {updated_rows[0]}")

    # Delete
    deleted = client.unlink(OdooModel.TODO_TASK, [task_id])
    remaining = client.search_read(
        OdooModel.TODO_TASK,
        domain=[["id", "=", task_id]],
        fields=["id"],
        limit=1,
    )
    print(f"[DELETE] Unlinked task id={task_id} (ok={deleted}, remaining={len(remaining)})")
