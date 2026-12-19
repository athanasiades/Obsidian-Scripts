import { App, Modal, Setting, Notice } from 'obsidian';

// Type for the CSV All-in-One plugin API (loosely typed)
interface CsvAllInOnePlugin {
    readCSV(app: App, filePath: string): Promise<{ headers: Record<string, any>; rows: string[][] }>;
    appendRowToCSV(app: App, filePath: string, data: Record<string, string>): Promise<void>;
}

// Data shape for a CSV row
type RowData = Record<string, string>;

// Modal for collecting CSV row input
export class CsvInputModal extends Modal {
    private headers: string[];
    private inputs: Record<string, HTMLInputElement> = {};
    private onSubmit: (row: RowData) => void;

    constructor(app: App, headers: string[], onSubmit: (row: RowData) => void) {
        super(app);
        this.headers = headers;
        this.onSubmit = onSubmit;
        this.titleEl.setText('Add CSV Row');
        this.buildForm();
    }

    private buildForm(): void {
        const container = this.contentEl;

        this.headers.forEach(header => {
            new Setting(container)
                .setName(header)
                .addText(text => {
                    text.setPlaceholder(header);
                    text.onChange(value => {
                        this.inputs[header].value = value;
                    });
                    // Store reference to input element
                    this.inputs[header] = text.inputEl;
                });
        });

        new Setting(container)
            .addButton(button =>
                button
                    .setButtonText('Submit')
                    .setCta()
                    .onClick(() => this.handleSubmit())
            );
    }

    private handleSubmit(): void {
        const row: RowData = {};
        this.headers.forEach(header => {
            row[header] = this.inputs[header]?.value || '';
        });
        this.close();
        this.onSubmit(row);
    }
}

// Main logic to read headers, open modal, and append row
(async () => {
    const plugin = app.plugins.plugins['obsidian-csv-all-in-one'] as CsvAllInOnePlugin | undefined;
    if (!plugin) {
        new Notice('❌ CSV All-in-One plugin not found or not enabled.');
        return;
    }

    const filePath = "Athanasiades/Wealth/Job Search/04.02 - Plan Time - Not Applied/TRC - 2025-04-23 - Rejected Positions.csv";

    // Read CSV to get headers
    const result = await plugin.readCSV(app, filePath);
    const headers = Object.keys(result.headers);

    // Show input modal
    new CsvInputModal(app, headers, async (row: RowData) => {
        await plugin.appendRowToCSV(app, filePath, row);
        new Notice('✅ Row appended to CSV!');
    }).open();
})();
