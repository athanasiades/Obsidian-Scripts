// =============================================================================
// appendCSVModal.js
// Obsidian Inline Script (no module.exports — runs directly in inline context)
// -----------------------------------------------------------------------------
// PURPOSE:
//   Opens a modal dialog to collect job application details and appends a new
//   row to a specific CSV file tracking rejected job positions. Uses the
//   CSV All-in-One plugin's AppendRowToCSV API.
//
// BEHAVIOR:
//   - Defines an ExampleModal class (extends Obsidian's Modal) with five
//     text input fields: Job Title, Company, Requisition Number, Reason, Link
//   - On Submit: closes the modal, assembles a row object with today's date
//     and all field values, then calls CSVPlugin.AppendRowToCSV() to write
//     it to the hardcoded CSV file path
//   - Instantiates and opens the modal immediately on script execution
//
// USAGE:
//   Run as an inline script (e.g., via a Templater or Meta Bind button call).
//   Requires the "CSV All-in-One" plugin to be installed and enabled.
//   Update the filePath constant to match your vault's CSV file location.
//
// INPUTS:  All via modal form fields (title, company, req#, reason, link)
//
// OUTPUTS:
//   Appends one row to:
//   "Athanasiades/Wealth/Job Search/04.02 - Plan Time - Not Applied/
//    TRC - 2025-04-23 - Rejected Positions.csv"
//
// NOTE: Uses `this.App` (capital A) in the modal instantiation call, which
//       may fail depending on execution context. If errors occur, try `app`
//       (lowercase) instead. Flagged for review.
// =============================================================================

const { App, Modal, Setting } = require('obsidian');
const CSVPlugin = App.plugins.plugins['csv-allinone'];


class ExampleModal extends Modal {
    constructor(App, result) {
        super(App);
        this.setTitle('');

        let title = '';
        new Setting(this.contentEl)
            .setName('Job Title')
            .addText((text) =>
                text.onChange((value) => {
                    title = value;
                }));

        let company = '';
        new Setting(this.contentEl)
            .setName('Company')
            .addText((text) =>
                text.onChange((value) => {
                    company = value;
                }));

        let req = '';
        new Setting(this.contentEl)
            .setName('Requisition Number')
            .addText((text) =>
                text.onChange((value) => {
                    req = value;
                }));

        let reason = '';
        new Setting(this.contentEl)
            .setName('Reason')
            .addText((text) =>
                text.onChange((value) => {
                    reason = value;
                }));

        let link = '';
        new Setting(this.contentEl)
            .setName('Link to the possition')
            .addText((text) =>
                text.onChange((value) => {
                    link = value;
                }));

        new Setting(this.contentEl)
            .addButton((btn) =>
                btn
                    .setButtonText('Submit')
                    .setCta()
                    .onClick(() => {
                        this.close();
                        result = {
                            Date: moment().format("YYYY-MM-DD"), Title: title, Company: company, 'Req Number': req, Reason: reason, Link:link};
                        onSubmit(result);
                    }));
    }
}


new ExampleModal(this.App, (result) => {
    (async () => {
        const filePath = "Athanasiades/Wealth/Job Search/04.02 - Plan Time - Not Applied/TRC - 2025-04-23 - Rejected Positions.csv"; 
        // Get the plugin
        if (!CSVPlugin) {
            console.log("❌ CSV All-in-One plugin not found or not enabled.");
            return;
        }


        // Append the row using the plugin's method
        await CSVPlugin.AppendRowToCSV(App, filePath, result);

        console.log("✅ Row Appended to CSV!");
    })();
}).open();
