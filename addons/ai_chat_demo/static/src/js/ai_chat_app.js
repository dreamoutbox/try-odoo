/** @odoo-module **/
import { Component, onMounted, onPatched, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const CHAT_FIELDS = ["name", "llm_model"];
const MESSAGE_FIELDS = ["role", "content"];

/**
 * ChatGPT-style client action: chat list on the left, bubbles and input on the right.
 * Chats are created lazily on the first send so there are no empty chats.
 */
export class AiChatApp extends Component {
    static template = "ai_chat_demo.AiChatApp";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.messagesRef = useRef("messages");
        this.state = useState({
            chats: [],
            activeChatId: null,
            messages: [],
            allowedModels: [],
            selectedModel: "",
            draft: "",
            isSending: false,
        });
        onMounted(() => this.loadInitialData());
        onPatched(() => this.scrollToBottom());
    }

    async loadInitialData() {
        this.state.allowedModels = await this.orm.call("ai.chat", "get_allowed_models", []);
        this.state.selectedModel = this.state.allowedModels[0] || "";
        await this.loadChats();
    }

    async loadChats() {
        this.state.chats = await this.orm.searchRead("ai.chat", [], CHAT_FIELDS, {
            order: "write_date desc, id desc",
        });
    }

    async selectChat(chat) {
        this.state.activeChatId = chat.id;
        this.state.messages = await this.orm.searchRead(
            "ai.chat.message",
            [["chat_id", "=", chat.id]],
            MESSAGE_FIELDS,
            { order: "id" }
        );
        if (this.state.allowedModels.includes(chat.llm_model)) {
            this.state.selectedModel = chat.llm_model;
        }
    }

    startNewChat() {
        this.state.activeChatId = null;
        this.state.messages = [];
    }

    async deleteChat(chat) {
        if (!window.confirm(`Delete "${chat.name}"?`)) {
            return;
        }
        await this.orm.unlink("ai.chat", [chat.id]);
        if (this.state.activeChatId === chat.id) {
            this.startNewChat();
        }
        await this.loadChats();
    }

    onKeydown(ev) {
        if (ev.key === "Enter" && !ev.shiftKey) {
            ev.preventDefault();
            this.sendMessage();
        }
    }

    async sendMessage() {
        const text = this.state.draft.trim();
        if (!text || this.state.isSending || !this.state.selectedModel) {
            return;
        }
        this.state.isSending = true;
        this.state.draft = "";
        this.state.messages.push({ id: `pending-${Date.now()}`, role: "user", content: text });
        try {
            if (!this.state.activeChatId) {
                const [newChatId] = await this.orm.create("ai.chat", [{}]);
                this.state.activeChatId = newChatId;
            }
            const result = await this.orm.call(
                "ai.chat",
                "send_message",
                [[this.state.activeChatId], text, this.state.selectedModel]
            );
            this.state.messages.push({
                id: `reply-${Date.now()}`,
                role: "assistant",
                content: result.reply,
            });
            await this.loadChats();
        } catch (error) {
            // Server rolled back, so drop the optimistic bubble and give the text back.
            this.state.messages.pop();
            this.state.draft = text;
            throw error;
        } finally {
            this.state.isSending = false;
        }
    }

    scrollToBottom() {
        const container = this.messagesRef.el;
        if (container) {
            container.scrollTop = container.scrollHeight;
        }
    }
}

registry.category("actions").add("ai_chat_demo.chat_client", AiChatApp);
