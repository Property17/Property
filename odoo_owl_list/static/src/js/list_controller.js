/** @odoo-module **/

import { ListController } from "@web/views/list/list_controller";
import { registry } from "@web/core/registry";
import { listView } from "@web/views/list/list_view";
import { useState } from "@odoo/owl";

export class OdooOWLListController extends ListController {
    setup() {
        super.setup();
        this.customState = useState({
            showReminderButton: true,
        });
    }

    openExpirationReminder() {
        this.customState.showReminderButton = false;
        this.actionService.doAction(
            "mm_property_inherit_new.action_tenancy_expiration_reminder"
        );
    }

    get showReminderButton() {
        return this.customState.showReminderButton;
    }
}

registry.category("views").add("owl_list_controller", {
    ...listView,
    Controller: OdooOWLListController,
    buttonTemplate: "odoo_owl_list.ListView.Buttons",
});
