const OffsetDailyNote = async (params) => {
    const { app, quickAddApi } = params;

    // 1. Prompt for offset
    const input = await quickAddApi.inputPrompt("Date offset (days):", "0");
    if (input === null) return; // user cancelled
    const dos = parseInt(input, 10);
    if (isNaN(dos)) {
        new Notice("Invalid offset — enter a number.");
        return;
    }

    // 2. Calculate target date
    const dateForPage = moment().add(dos, "day");
    const fileName = dateForPage.format("YYYY-MM-DD - dddd - ww");
    const folder = "Athanasiades/1. Atlas"; // ← your daily notes folder
    const templatePath = "Athanasiades/3.1 Supporting/Templates/Daily Note.md"; // ← your template path
    const filePath = `${folder}/${fileName}.md`;

    // 3. Guard: skip if note already exists
    const existing = app.vault.getAbstractFileByPath(filePath);
    if (existing) {
        new Notice(`Note already exists: ${fileName}`);
        await app.workspace.getLeaf().openFile(existing);
        return;
    }

    // 4. Read template and replace Templater-style date tokens
    const templateFile = app.vault.getAbstractFileByPath(templatePath);
    if (!templateFile) {
        new Notice("Template file not found.");
        return;
    }

    // 5. Let Templater process the template into the new file
    const templater = app.plugins.plugins["templater-obsidian"];
    const newFile = await app.vault.create(filePath, "");
    await templater.templater.write_template_to_file(templateFile, newFile);

    // 6. Open the new note
    await app.workspace.getLeaf().openFile(newFile);
    new Notice(`Created: ${fileName}`);
};

module.exports = OffsetDailyNote;