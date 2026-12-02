/** @odoo-module **/
import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const ALLOWED_MODEL = "ai.chat.allowed.model";
const SEQUENCE_STEP = 10;

/**
 * Table of allowed model ids with an input row at the bottom.
 * Changes are saved to the database immediately via RPC, so the settings form
 * never becomes dirty (no "Unsaved changes" dialog) and Enter in the input adds a row.
 */
export class AllowedModelsField extends Component {
    static template = "ai_chat_demo.AllowedModelsField";
    static props = { ...standardFieldProps };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.state = useState({ rows: [], newModelId: "" });
        onWillStart(() => this.loadRows());
    }

    async loadRows() {
        this.state.rows = await this.orm.searchRead(ALLOWED_MODEL, [], ["model_id"], {
            order: "sequence, id",
        });
    }

    async addRow() {
        const modelId = this.state.newModelId.trim();
        if (!modelId) {
            return;
        }
        if (this.state.rows.some((row) => row.model_id === modelId)) {
            this.notification.add(`"${modelId}" is already in the list.`, { type: "warning" });
            return;
        }
        const sequence = (this.state.rows.length + 1) * SEQUENCE_STEP;
        await this.orm.create(ALLOWED_MODEL, [{ model_id: modelId, sequence }]);
        this.state.newModelId = "";
        await this.loadRows();
    }

    async removeRow(row) {
        await this.orm.unlink(ALLOWED_MODEL, [row.id]);
        await this.loadRows();
    }

    onInputKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            this.addRow();
        }
    }
}

registry.category("fields").add("ai_chat_allowed_models", {
    component: AllowedModelsField,
    supportedTypes: ["char"],
});
