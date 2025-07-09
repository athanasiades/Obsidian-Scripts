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




