/** @odoo-module **/

import { ListController } from "@web/views/list/list_controller";
import { registry } from "@web/core/registry";
import { listView } from "@web/views/list/list_view";
import { proxy } from "@odoo/owl";

export class OdooOWLListController extends ListController {
    setup() {
        super.setup();
        // Owl 3: useState was removed; proxy provides reactive state.
        this.customState = proxy({
            showReminderButton: true,
        });
    }

    openExpirationReminder() {
        this.customState.showReminderButton = false;
        this.actionService.doAction(
            "mm_property_inherit_new.action_open_tenancy_renewal_reminder"
        );
    }

    get showReminderButton() {
        return this.customState.showReminderButton;
    }
}

// Named js_class only — do not replace the default "list" view.
registry.category("views").add("owl_list_controller", {
    ...listView,
    Controller: OdooOWLListController,
    buttonTemplate: "odoo_owl_list.ListView.Buttons",
});
